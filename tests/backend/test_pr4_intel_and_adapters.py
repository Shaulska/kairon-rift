# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""PR 4 backend, KB matchups, BYOD CSV scrim import, Leaguepedia/SoloQ sync CLIs, and OpsRunner backoff tests."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import threading
from urllib.parse import parse_qs, urlsplit

from fastapi.testclient import TestClient
import pytest

from rift_oracle.adapters.kb.leaguepedia import LeaguepediaAdapter
from rift_oracle.adapters.kb.leaguepedia_sync import LeaguepediaCargoClient, normalize_cargo_row
from rift_oracle.adapters.kb.riot_soloq import RiotSoloqAdapter
from rift_oracle.app import create_app
from rift_oracle.kb_store import build_kb
from rift_oracle.ops_runner import OpsRunner
from tests.adapters.test_phase_b2_kb_adapters import Catalog, LEAGUES, edition, rows, source

ROOT = Path(__file__).resolve().parents[2]


def _build_matchups_kb_with_soloq(folder: Path) -> Path:
    db = folder / "pr4-matchups.sqlite"
    catalog = Catalog([edition(folder, "16.9", size=25), edition(folder, "27.1", size=25)])
    oe_rows: list[dict] = []
    # 5 games across Tier-1 leagues on patch 27.01 so C1 vs C6 (TOP), C3 vs C8 (MIDDLE),
    # C4+C5 vs C9+C10 (BOT_2V2), and C3+C2 vs C8+C7 (MID_JGL_2V2) are populated deterministically.
    for idx in range(5):
        game_rows = list(rows(f"g{idx}", LEAGUES[idx % 5], patch="27.01"))
        for r in game_rows:
            if idx % 2 == 1:
                r["result"] = "0" if r["result"] == "1" else "1"
            if r["position"] == "bot" and r["side"] == "Blue":
                r["golddiffat15"] = "320"
            elif r["position"] == "sup" and r["side"] == "Blue":
                r["golddiffat15"] = "180"
            elif r["position"] == "mid" and r["side"] == "Blue":
                r["golddiffat15"] = "400"
            elif r["position"] == "jng" and r["side"] == "Blue":
                r["golddiffat15"] = "-100"
        oe_rows.extend(game_rows)
    # 1 extra sparse matchup on patch 16.09 with C21 top so sparse_support=True is covered without ban collision.
    sparse_rows = list(rows("sparse1", "LCK", patch="16.09"))
    for r in sparse_rows:
        if r["champion"] == "Champion 1":
            r["champion"] = "Champion 21"
        if r.get("pick1") == "C1":
            r["pick1"] = "C21"
    oe_rows.extend(sparse_rows)

    # Separate Pro SoloQ cohort for C1 and C4 (must NEVER alter PRO_STAGE win rates).
    accounts = [
        {
            "pro_player_id": "pro-top-1",
            "player_name": "North",
            "team_id": "Aurora",
            "league": "LCK",
            "role": "TOP",
            "provider_puuid": "secret-puuid-pr4-1",
            "region": "KR",
            "link_status": "VERIFIED_PRO_ACCOUNT",
            "verified_at_utc": "2026-12-01T00:00:00Z",
            "verification_source": "Synthetic roster",
        },
        {
            "pro_player_id": "pro-bot-1",
            "player_name": "South",
            "team_id": "Aurora",
            "league": "LCK",
            "role": "BOTTOM",
            "provider_puuid": "secret-puuid-pr4-2",
            "region": "KR",
            "link_status": "VERIFIED_PRO_ACCOUNT",
            "verified_at_utc": "2026-12-01T00:00:00Z",
            "verification_source": "Synthetic roster",
        },
    ]
    soloq_matches = []
    for day in range(1, 5):
        soloq_matches.append(
            {
                "metadata": {"matchId": f"KR_PR4_{day}"},
                "info": {
                    "gameVersion": "27.1.12.3",
                    "gameStartTimestamp": int(datetime(2027, 1, day, tzinfo=UTC).timestamp() * 1000),
                    "queueId": 420,
                    "participants": [
                        {
                            "puuid": "secret-puuid-pr4-1",
                            "championName": "C1",
                            "teamPosition": "TOP",
                            "win": True,
                            "item0": 3078,
                            "item1": 3111,
                            "perks": {"styles": [{"selections": [{"perk": 8010}]}]},
                        },
                        {
                            "puuid": "secret-puuid-pr4-2",
                            "championName": "C4",
                            "teamPosition": "BOTTOM",
                            "win": False,
                            "item0": 3031,
                            "perks": {"styles": [{"selections": [{"perk": 8008}]}]},
                        },
                    ],
                },
            }
        )
    roster_file = folder / "soloq-roster.json"
    matches_file = folder / "soloq-matches.json"
    roster_file.write_text(json.dumps(accounts))
    matches_file.write_text(json.dumps(soloq_matches))

    build_kb(
        db,
        catalog,
        [source(folder, oe_rows)],
        synthetic=True,
        soloq=RiotSoloqAdapter(roster_file, matches_file),
    )
    return db


def test_kb_matchups_1v1_2v2_and_soloq_isolation(postgres, tmp_path):
    db = _build_matchups_kb_with_soloq(tmp_path)
    runner = OpsRunner(tmp_path / "ops")
    runner.patch_analyzer.register_snapshot(build="27.01.1", observed_at_utc="2027-01-01T00:00:00Z", champions={})

    with TestClient(create_app(postgres.get_uri(), kb_db_path=db, ops_runner=runner)) as client:
        # 1v1 TOP lane filter on active 27.01 regime (5 games: Blue won 3, lost 2).
        resp = client.get("/v1/kb/matchups?mode=1v1&lane=TOP&champion_id=C1")
        assert resp.status_code == 200
        assert resp.headers["cache-control"] == "no-store"
        body = resp.json()
        assert body["configured"] is True
        assert body["mode"] == "1v1"
        assert body["lane"] == "TOP"
        assert body["source_cohort"] == "PRO_STAGE"
        assert body["cohort_exclusion_policy"] == "TIER1_MAJOR_ONLY"
        assert body["detail_availability"] == {
            "scoreboard_comp": "AVAILABLE",
            "lane_delta_15m": "AVAILABLE_WHEN_OBSERVED",
            "lane_delta_7m": "NOT_AVAILABLE_IN_KB",
            "pro_stage_builds_runes": "NOT_AVAILABLE_IN_KB",
            "soloq_top_items_runes": "SEPARATE_SOLOQ_COHORT",
        }
        assert len(body["matchups"]) == 1
        top_entry = body["matchups"][0]
        assert top_entry["ally_champions"] == ["C1"]
        assert top_entry["enemy_champions"] == ["C6"]
        assert top_entry["games"] == 5
        assert top_entry["wins"] == 3
        assert top_entry["prior_weight_m"] == 10.0
        assert top_entry["shrunk_win_rate"] == pytest.approx((3 + 5.0) / (5 + 10.0))
        assert top_entry["sparse_support"] is False
        assert len(top_entry["wilson_95"]) == 2
        assert top_entry["wilson_95"][0] < top_entry["wins"] / top_entry["games"] < top_entry["wilson_95"][1]
        assert top_entry["lane_delta_15m_avg"] == pytest.approx(42.0)
        assert top_entry["lane_delta_15m_n"] == 5
        assert len(top_entry["sample_matches"]) == 5
        assert len(top_entry["sample_matches"][0]["ally_comp"]) == 5
        assert len(top_entry["sample_matches"][0]["enemy_comp"]) == 5
        # Verify SoloQ reference is separate and never blended into PRO_STAGE wins/games (5 stage, 4 soloq).
        assert len(top_entry["soloq_reference"]) == 1
        sq = top_entry["soloq_reference"][0]
        assert sq["source_cohort"] == "PRO_PLAYER_SOLOQ"
        assert sq["evidence_basis"] == "SOLOQ_EARLY_SIGNAL"
        assert sq["champion_id"] == "C1"
        assert sq["games"] == 4
        assert 3078 in sq["top_items"] and 8010 in sq["top_runes"]

        # 1v1 MIDDLE lane filter.
        mid = client.get("/v1/kb/matchups?mode=1v1&lane=MIDDLE&champion_id=c3").json()
        assert len(mid["matchups"]) == 1
        assert mid["matchups"][0]["ally_champions"] == ["C3"]
        assert mid["matchups"][0]["enemy_champions"] == ["C8"]
        assert mid["matchups"][0]["lane_delta_15m_avg"] == pytest.approx(400.0)

        # Sparse support check on archival patch 26.09, recorded by the source as 16.09 (1 game < 5).
        sparse = client.get("/v1/kb/matchups?mode=1v1&lane=TOP&champion_id=C21&from_patch=26.09&to_patch=26.09").json()
        assert len(sparse["matchups"]) == 1
        assert sparse["matchups"][0]["games"] == 1
        assert sparse["matchups"][0]["sparse_support"] is True

        # 2v2 BOT_2V2 duo matchup (combined mean of +320 and +180 = +250).
        bot2 = client.get("/v1/kb/matchups?mode=2v2&lane=BOT_2V2&champion_id=C4").json()
        assert bot2["mode"] == "2v2" and bot2["lane"] == "BOT_2V2"
        assert len(bot2["matchups"]) == 1
        duo = bot2["matchups"][0]
        assert duo["ally_champions"] == ["C4", "C5"]
        assert duo["enemy_champions"] == ["C9", "C10"]
        assert duo["games"] == 5 and duo["wins"] == 3
        assert duo["lane_delta_15m_avg"] == pytest.approx(250.0)
        assert duo["lane_delta_15m_n"] == 5
        assert len(duo["sample_matches"]) == 5
        assert duo["soloq_reference"][0]["champion_id"] == "C4"

        # 2v2 MID_JGL_2V2 duo matchup (combined mean of +400 and -100 = +150).
        mj2 = client.get("/v1/kb/matchups?mode=2v2&lane=MID_JGL_2V2&champion_id=C3").json()
        assert len(mj2["matchups"]) == 1
        mj_entry = mj2["matchups"][0]
        assert mj_entry["ally_champions"] == ["C3", "C2"]
        assert mj_entry["enemy_champions"] == ["C8", "C7"]
        assert mj_entry["lane_delta_15m_avg"] == pytest.approx(150.0)

        # Invalid mode/lane combination fails cleanly with 422 INVALID_SCHEMA.
        bad = client.get("/v1/kb/matchups?mode=1v1&lane=BOT_2V2")
        assert bad.status_code == 422 and bad.json()["error"]["code"] == "INVALID_SCHEMA"
        bad2 = client.get("/v1/kb/matchups?mode=2v2&lane=TOP")
        assert bad2.status_code == 422 and bad2.json()["error"]["code"] == "INVALID_SCHEMA"

    # Unconfigured KB returns configured=False without 500/503.
    with TestClient(create_app(postgres.get_uri(), kb_db_path=None)) as unconf:
        r = unconf.get("/v1/kb/matchups")
        assert r.status_code == 200
        assert r.json()["configured"] is False
        assert r.json()["matchups"] == []


def test_byod_csv_scrim_import_quarantine_draft_id_null_and_rbac(postgres, tmp_path):
    # Mix: 1 valid picks-only game (draft_id=None), 1 valid full-draft-order game (draft_id set),
    # and 1 bad game (invalid patch) in the same CSV with UTF-8 BOM.
    csv_lines = [
        "\ufeffgameid,patch,date,side,position,champion,teamname,result,gamelength,pick1,pick2,pick3,pick4,pick5,firstpick",
        # Valid picks-only game (no pick1..pick5 / firstpick)
        "SCRIM_G1,27.01,2027-01-10T15:00:00Z,Blue,top,Ahri,Team Alpha,1,1820,,,,,,",
        "SCRIM_G1,27.01,2027-01-10T15:00:00Z,Blue,jng,Lee Sin,Team Alpha,1,1820,,,,,,",
        "SCRIM_G1,27.01,2027-01-10T15:00:00Z,Red,top,Gnar,Rival Nine,0,1820,,,,,,",
        "SCRIM_G1,27.01,2027-01-10T15:00:00Z,Red,jng,Vi,Rival Nine,0,1820,,,,,,",
        # Valid game WITH complete pick1..5 + firstpick
        "SCRIM_G2,27.01,2027-01-11T16:00:00Z,Red,top,Renekton,Team Alpha,0,1900,Renekton,Sejuani,Orianna,Jinx,Nautilus,0",
        "SCRIM_G2,27.01,2027-01-11T16:00:00Z,Red,jng,Sejuani,Team Alpha,0,1900,Renekton,Sejuani,Orianna,Jinx,Nautilus,0",
        "SCRIM_G2,27.01,2027-01-11T16:00:00Z,Blue,top,KSante,Rival Ten,1,1900,KSante,Viego,Azir,Varus,Rell,1",
        "SCRIM_G2,27.01,2027-01-11T16:00:00Z,Blue,jng,Viego,Rival Ten,1,1900,KSante,Viego,Azir,Varus,Rell,1",
        # Malformed game (bad patch) -> quarantined while valid games succeed
        "SCRIM_BAD,notapatch,2027-01-12T15:00:00Z,Blue,top,Lux,Team Alpha,1,1500,,,,,,",
        "SCRIM_BAD,notapatch,2027-01-12T15:00:00Z,Red,top,Zed,Rival Bad,0,1500,,,,,,",
    ]
    csv_text = "\n".join(csv_lines) + "\n"

    coach_a = secrets.token_hex(16)
    viewer_a = secrets.token_hex(16)
    coach_b = secrets.token_hex(16)
    staff_auth = {
        "session_secret": secrets.token_hex(32),
        "accounts": [
            {"actor_id": "coach-a", "display_name": "Coach A", "team_id": "team-alpha", "role": "COACH", "token": coach_a},
            {"actor_id": "viewer-a", "display_name": "Viewer A", "team_id": "team-alpha", "role": "VIEWER", "token": viewer_a},
            {"actor_id": "coach-b", "display_name": "Coach B", "team_id": "team-beta", "role": "COACH", "token": coach_b},
        ],
    }

    with TestClient(create_app(postgres.get_uri(), staff_auth=staff_auth)) as client:
        hdr_a = {"Authorization": f"Bearer {coach_a}"}
        hdr_viewer = {"Authorization": f"Bearer {viewer_a}"}
        hdr_b = {"Authorization": f"Bearer {coach_b}"}

        # VIEWER receives 403 FORBIDDEN_ROLE.
        denied = client.post(
            "/v1/scrims/import-csv",
            headers=hdr_viewer,
            json={"csv_text": csv_text, "ally_team_name": "Team Alpha", "preview_only": True},
        )
        assert denied.status_code == 403
        assert denied.json()["error"]["code"] == "FORBIDDEN_ROLE"

        # Preview pass: does not persist, reports 2 valid + 1 quarantined.
        prev = client.post(
            "/v1/scrims/import-csv",
            headers=hdr_a,
            json={"csv_text": csv_text, "ally_team_name": "Team Alpha", "preview_only": True},
        )
        assert prev.status_code == 200
        pdata = prev.json()
        assert pdata["preview_only"] is True
        assert pdata["source_cohort"] == "PRIVATE_CLUB_SCRIM"
        assert pdata["visibility"] == "TEAM_PRIVATE"
        assert pdata["live_scrim_telemetry_status"] == "SCRIM_FEED_NOT_PROVISIONED"
        assert pdata["total_games_seen"] == 3
        assert pdata["imported_count"] == 2
        assert pdata["duplicate_count"] == 0
        assert pdata["quarantined_count"] == 1
        assert pdata["quarantined_rows"][0]["game_id"] == "SCRIM_BAD"
        assert pdata["quarantined_rows"][0]["field"] == "patch"
        assert client.get("/v1/scrims", headers=hdr_a).json()["scrims"] == []

        # Commit pass: imports both valid games and quarantines SCRIM_BAD.
        commit = client.post(
            "/v1/scrims/import-csv",
            headers=hdr_a,
            json={"csv_text": csv_text, "ally_team_name": "Team Alpha", "note": "Block 1", "preview_only": False},
        )
        assert commit.status_code == 200
        cdata = commit.json()
        assert cdata["preview_only"] is False
        assert cdata["imported_count"] == 2
        assert cdata["duplicate_count"] == 0
        assert cdata["quarantined_count"] == 1

        # Re-upload same CSV: deduplicates both valid games cleanly.
        dup = client.post(
            "/v1/scrims/import-csv",
            headers=hdr_a,
            json={"csv_text": csv_text, "ally_team_name": "Team Alpha", "preview_only": False},
        )
        assert dup.status_code == 200
        assert dup.json()["imported_count"] == 0
        assert dup.json()["duplicate_count"] == 2
        assert dup.json()["quarantined_count"] == 1

        # Verify GET /v1/scrims preserves draft_id=NULL for picks-only game while including its picks in champion_summary!
        listed = client.get("/v1/scrims", headers=hdr_a).json()
        assert len(listed["scrims"]) == 2
        assert listed["pick_order_eligible_count"] == 1
        by_opp = {s["opponent_label"]: s for s in listed["scrims"]}
        assert by_opp["Rival Nine"]["draft_id"] is None
        assert by_opp["Rival Nine"]["draft_order_known"] is False
        assert by_opp["Rival Ten"]["draft_id"] == "oe:SCRIM_G2"
        assert by_opp["Rival Ten"]["draft_order_known"] is True
        summary_ids = {c["champion_id"] for c in listed["champion_summary"]}
        assert {"Ahri", "LeeSin", "Renekton", "Sejuani"}.issubset(summary_ids)

        # Cross-team isolation: Coach B sees 0 scrims and cannot delete Team Alpha's scrim.
        listed_b = client.get("/v1/scrims", headers=hdr_b).json()
        assert listed_b["scrims"] == []
        assert listed_b["champion_summary"] == []
        del_b = client.delete(f"/v1/scrims/{listed['scrims'][0]['scrim_id']}", headers=hdr_b)
        assert del_b.status_code == 403 and del_b.json()["error"]["code"] == "FORBIDDEN_TEAM"


def test_leaguepedia_cargo_sync_cli_tier1_429_and_kb_ingestion(tmp_path):
    state = {"calls": 0}
    sample_rows = [
        # Admitted Tier-1 LCK game
        {
            "title": {
                "GameId": "LCK_2027_G1",
                "League": "LCK",
                "Patch": "27.01",
                "DateTime UTC": "2027-01-12T10:00:00Z",
                "Team1": "Aurora",
                "Team2": "Ember",
                "Winner": "1",
                "GameNumber": "1",
                "FirstPickSide": "BLUE",
                "Team1Picks": "C1,C2,C3,C4,C5",
                "Team1Roles": "TOP,JUNGLE,MIDDLE,BOTTOM,SUPPORT",
                "Team1Bans": "C11,C12,C13,C14,C15",
                "Team2Picks": "C6,C7,C8,C9,C10",
                "Team2Roles": "TOP,JUNGLE,MIDDLE,BOTTOM,SUPPORT",
                "Team2Bans": "C16,C17,C18,C19,C20",
            }
        },
        # Academy league -> MUST be excluded
        {
            "title": {
                "GameId": "LCKCL_2027_G1",
                "League": "LCK CL",
                "Patch": "27.01",
                "DateTime UTC": "2027-01-12T12:00:00Z",
                "Team1": "Acad A",
                "Team2": "Acad B",
                "Winner": "1",
            }
        },
        # Non-Tier-1 minor league -> MUST be excluded
        {
            "title": {
                "GameId": "CBLOL_2027_G1",
                "League": "CBLOL",
                "Patch": "27.01",
                "DateTime UTC": "2027-01-12T13:00:00Z",
                "Team1": "Minor A",
                "Team2": "Minor B",
                "Winner": "2",
            }
        },
    ]

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            state["calls"] += 1
            if state["calls"] == 1:
                self.send_response(429)
                self.send_header("Retry-After", "0")
                self.end_headers()
                return
            qs = parse_qs(urlsplit(self.path).query)
            offset = int(qs.get("offset", ["0"])[0])
            payload = {"cargoquery": sample_rows if offset == 0 else []}
            raw = json.dumps(payload).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        out_json = tmp_path / "leaguepedia.json"
        proc = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts/sync_leaguepedia_cargo.py"),
                "--base-url",
                f"http://127.0.0.1:{port}/api.php",
                "--rate-limit-seconds",
                "0",
                "--since",
                "2027-01-01T00:00:00Z",
                "--limit",
                "50",
                "--out",
                str(out_json),
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, proc.stderr
        assert state["calls"] >= 2  # Hit 429 once and succeeded on retry
        emitted = json.loads(out_json.read_text())
        assert emitted["license_tag"] == "CC_BY_SA_3_0"
        assert emitted["admitted_count"] == 1
        assert emitted["excluded_counts"]["ACADEMY_OR_TIER2_EXCLUDED"] == 1
        assert emitted["excluded_counts"]["NON_TIER1_LEAGUE"] == 1

        # Verify direct ingestion through LeaguepediaAdapter into a valid tier1-v1 KB SQLite DB.
        kb_db = tmp_path / "lp-kb.sqlite"
        receipt = build_kb(kb_db, Catalog([edition(tmp_path, "27.1")]), [LeaguepediaAdapter(out_json)], synthetic=True)
        assert receipt["total_matches"] == 1
        assert receipt["quarantined"] == 0
    finally:
        server.shutdown()
        server.server_close()

    # Non-loopback host MUST reject rate_limit_seconds < 1.0.
    with pytest.raises(ValueError, match="rate_limit_seconds >= 1.0"):
        LeaguepediaCargoClient(base_url="https://lol.fandom.com/api.php", rate_limit_seconds=0.5)


def test_wf119_f7_leaguepedia_sync_max_pages_bound_and_tier1_where_clause():
    seen_queries: list[dict[str, list[str]]] = []

    class PagingHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            qs = parse_qs(urlsplit(self.path).query)
            seen_queries.append(qs)
            offset = int(qs.get("offset", ["0"])[0])
            # Return full page of 2 Tier-1 rows per request so pagination would continue unless bounded by max_pages.
            batch = [
                {
                    "title": {
                        "GameId": f"LCK_PAGE_{offset + idx}",
                        "League": "LCK",
                        "Patch": "27.01",
                        "DateTime UTC": "2027-01-12T10:00:00Z",
                        "Team1": "Aurora",
                        "Team2": "Ember",
                        "Winner": "1",
                    }
                }
                for idx in range(2)
            ]
            raw = json.dumps({"cargoquery": batch}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), PagingHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        client = LeaguepediaCargoClient(
            base_url=f"http://127.0.0.1:{port}/api.php",
            rate_limit_seconds=0.0,
            max_pages=2,
        )
        result = client.sync(limit=10, page_size=2, since_utc="2027-01-01T00:00:00Z")
        assert result["pages_fetched"] == 2
        assert result["truncated_by_max_pages"] is True
        assert result["admitted_count"] == 4
        assert len(seen_queries) == 2
        assert "ScoreboardGames" in seen_queries[0]["tables"][0]
        assert "PicksAndBansS7" in seen_queries[0]["tables"][0]
        assert "Tournaments" in seen_queries[0]["tables"][0]
        assert seen_queries[0]["join_on"]
        where_clause = seen_queries[0]["where"][0]
        assert "League" in where_clause
        assert "DateTime_UTC >= '2027-01-01 00:00:00'" in where_clause
    finally:
        server.shutdown()
        server.server_close()

    with pytest.raises(ValueError, match="max_pages"):
        LeaguepediaCargoClient(base_url="http://127.0.0.1:9999/api.php", rate_limit_seconds=0.0, max_pages=0)


def test_leaguepedia_cargo_http_200_error_is_not_treated_as_empty_success():
    class ErrorHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            raw = json.dumps({"error": {"code": "unknown_action", "info": "Cargo query failed"}}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), ErrorHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        client = LeaguepediaCargoClient(
            base_url=f"http://127.0.0.1:{server.server_port}/api.php",
            rate_limit_seconds=0.0,
        )
        with pytest.raises(RuntimeError, match="Cargo API error"):
            client.sync(limit=10, page_size=10)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_leaguepedia_joined_row_normalizes_league_and_switched_sides():
    normalized = normalize_cargo_row({
        "League": "League of Legends Champions Korea",
        "ScoreTeam1": "Team Blue",
        "ScoreTeam2": "Team Red",
        "DraftTeam1": "Team Red",
        "DraftTeam2": "Team Blue",
        "DraftWinner": "1",
        "SwitchedSides": "1",
        "ScoreboardWinner": "Team Red",
        "GameNumber": "3",
        "Team1Pick1": "C1",
        "Team2Pick1": "C2",
        "Team1Role1": "TOP",
        "Team2Role1": "MID",
    })

    assert normalized["League"] == "LCK"
    assert normalized["Team1"] == "Team Blue"
    assert normalized["Team2"] == "Team Red"
    assert normalized["FirstPickSide"] == "RED"
    assert normalized["Winner"] == "2"
    assert normalized["Team1Pick1"] == "C2"
    assert normalized["Team2Pick1"] == "C1"
    assert normalized["Team1Role1"] == "MIDDLE"
    assert normalized["Team2Role1"] == "TOP"
    assert normalize_cargo_row(normalized) == normalized
    legacy_cache_row = {key: value for key, value in normalized.items() if key != "_kairon_normalized_sides"}
    assert normalize_cargo_row(legacy_cache_row) == normalized


def test_ops_runner_discarded_games_7_day_backoff_queue(postgres, tmp_path):
    ops_dir = tmp_path / "ops"
    runner = OpsRunner(ops_dir)
    t0 = datetime(2027, 1, 1, 12, 0, 0, tzinfo=UTC)

    # Attempt 1 -> PENDING_RETRY at t0 + 7d.
    r1 = runner.record_discarded_game("game-001", "leaguepedia", "MISSING_DRAFT", now_utc=t0)
    assert r1["attempts"] == 1
    assert r1["status"] == "PENDING_RETRY"
    assert r1["next_retry_at_utc"] == "2027-01-08T12:00:00Z"

    # Not due before 7 days; due at exact +7 days.
    assert runner.list_due_discarded_games(now_utc=t0 + timedelta(days=6, hours=23)) == []
    due = runner.list_due_discarded_games(now_utc=t0 + timedelta(days=7))
    assert [d["game_id"] for d in due] == ["game-001"]

    # Attempts 2 and 3 advance +7d each time while remaining PENDING_RETRY.
    t1 = t0 + timedelta(days=7)
    r2 = runner.record_discarded_game("game-001", "leaguepedia", "STILL_MISSING", now_utc=t1)
    assert r2["attempts"] == 2 and r2["status"] == "PENDING_RETRY"
    assert r2["next_retry_at_utc"] == "2027-01-15T12:00:00Z"

    t2 = t1 + timedelta(days=7)
    r3 = runner.record_discarded_game("game-001", "leaguepedia", "STILL_MISSING", now_utc=t2)
    assert r3["attempts"] == 3 and r3["status"] == "PENDING_RETRY"
    assert r3["next_retry_at_utc"] == "2027-01-22T12:00:00Z"

    # Attempt 4 reaches max_attempts=4 -> transitions cleanly to EXHAUSTED with next_retry_at_utc=None.
    t3 = t2 + timedelta(days=7)
    r4 = runner.record_discarded_game("game-001", "leaguepedia", "PERMANENT_MISSING", now_utc=t3)
    assert r4["attempts"] == 4
    assert r4["status"] == "EXHAUSTED"
    assert r4["next_retry_at_utc"] is None
    assert runner.list_due_discarded_games(now_utc=t3 + timedelta(days=30)) == []

    # Second game enters PENDING_RETRY; third game recovers to RECOVERED.
    runner.record_discarded_game("game-002", "oracles-elixir", "INCOMPLETE", now_utc=t0)
    runner.record_discarded_game("game-003", "leaguepedia", "TRANSIENT", now_utc=t0)
    rec = runner.mark_discarded_game_recovered("game-003", now_utc=t1)
    assert rec is not None and rec["status"] == "RECOVERED" and rec["next_retry_at_utc"] is None

    summary = runner.discarded_games_summary()
    assert summary.pending_retry == 1
    assert summary.exhausted == 1
    assert summary.recovered == 1

    # Verify OpsHealthResponse exposes discarded_games over read-only GET /v1/ops/health.
    with TestClient(create_app(postgres.get_uri(), ops_state_dir=ops_dir)) as client:
        health = client.get("/v1/ops/health")
        assert health.status_code == 200
        assert health.json()["discarded_games"] == {
            "pending_retry": 1,
            "exhausted": 1,
            "recovered": 1,
        }


def test_targeted_soloq_sync_cli_team_filter_secret_hygiene_and_adapter(tmp_path):
    secret_key = "RGAPI-test-secret-" + secrets.token_hex(8)
    requests_seen: list[str] = []

    match_payload = {
        "metadata": {"matchId": "KR_TARGET_1"},
        "info": {
            "gameVersion": "27.1.12.3",
            "gameStartTimestamp": int(datetime(2027, 1, 10, tzinfo=UTC).timestamp() * 1000),
            "queueId": 420,
            "participants": [
                {
                    "puuid": "resolved-puuid-aurora-1",
                    "championName": "C1",
                    "teamPosition": "TOP",
                    "win": True,
                    "item0": 3078,
                    "perks": {"styles": [{"selections": [{"perk": 8005}]}]},
                }
            ],
        },
    }

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            assert self.headers.get("X-Riot-Token") == secret_key
            requests_seen.append(self.path)
            if "/riot/account/v1/accounts/by-riot-id/North/KR1" in self.path:
                body = {"puuid": "resolved-puuid-aurora-1"}
            elif "/lol/match/v5/matches/by-puuid/resolved-puuid-aurora-1/ids" in self.path:
                body = ["KR_TARGET_1"]
            elif self.path.endswith("/lol/match/v5/matches/KR_TARGET_1"):
                body = match_payload
            else:
                self.send_response(404)
                self.end_headers()
                return
            raw = json.dumps(body).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        manifest = tmp_path / "accounts.json"
        manifest.write_text(
            json.dumps(
                {
                    "accounts": [
                        {
                            "pro_player_id": "pro-aurora-top",
                            "player_name": "North",
                            "team_id": "Aurora",
                            "league": "LCK",
                            "role": "TOP",
                            "region": "KR",
                            "game_name": "North",
                            "tag_line": "KR1",
                            "link_status": "VERIFIED_PRO_ACCOUNT",
                            "verified_at_utc": "2026-12-01T00:00:00Z",
                            "verification_source": "Official roster",
                        },
                        {
                            "pro_player_id": "pro-other-top",
                            "player_name": "OtherPlayer",
                            "team_id": "Ember",
                            "league": "LCK",
                            "role": "TOP",
                            "region": "KR",
                            "provider_puuid": "must-not-be-fetched",
                            "link_status": "VERIFIED_PRO_ACCOUNT",
                            "verified_at_utc": "2026-12-01T00:00:00Z",
                            "verification_source": "Official roster",
                        },
                    ]
                }
            )
        )
        out_matches = tmp_path / "soloq-out.json"
        out_roster = tmp_path / "soloq-roster.json"
        env = dict(os.environ)
        env["RIFT_RIOT_API_KEY"] = secret_key

        proc = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts/sync_soloq.py"),
                "--accounts",
                str(manifest),
                "--team",
                "aurora",
                "--count",
                "5",
                "--out",
                str(out_matches),
                "--roster-out",
                str(out_roster),
                "--base-url",
                f"http://127.0.0.1:{port}",
            ],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, proc.stderr
        # API key MUST NEVER appear in stdout, stderr, or emitted files.
        assert secret_key not in proc.stdout
        assert secret_key not in proc.stderr
        assert secret_key not in out_matches.read_text()
        assert secret_key not in out_roster.read_text()
        # Only target team's player was fetched; Ember player was never requested.
        assert not any("must-not-be-fetched" in p for p in requests_seen)
        assert any("KR_TARGET_1" in p for p in requests_seen)

        # Output parses cleanly via RiotSoloqAdapter into a valid tier1-v1 KB SQLite DB.
        kb_db = tmp_path / "soloq-kb.sqlite"
        receipt = build_kb(
            kb_db,
            Catalog([edition(tmp_path, "27.1")]),
            [],
            synthetic=True,
            soloq=RiotSoloqAdapter(out_roster, out_matches),
        )
        assert receipt["soloq_accounts"] == 1
        assert receipt["soloq_games"] == 1
        assert receipt["soloq_quarantined"] == 0
    finally:
        server.shutdown()
        server.server_close()
