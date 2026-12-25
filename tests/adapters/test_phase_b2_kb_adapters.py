"""Offline PA42 inputs. All names, editions and observations are fictional."""
from collections import Counter
import csv
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest

from rift_oracle.adapters.kb.ddragon_structural import Catalog
from rift_oracle.adapters.kb.grid_kb import GridAdapter
from rift_oracle.adapters.kb.leaguepedia import LeaguepediaAdapter
from rift_oracle.adapters.kb.models import LEAGUES, ROLES, Match, Quarantine
from rift_oracle.adapters.kb.oracles_elixir import OraclesElixirAdapter
from rift_oracle.kb_store import build_kb
from rift_oracle.patch_regimes import normalize_source_patch


def edition(folder, patch, size=20):
    path = folder / f"{patch}.json"
    data = {f"C{i}": {"id": f"C{i}", "key": str(i), "name": f"Champion {i}",
                      "tags": ["Tank", "Fighter"], "stats": {"attackrange": 125},
                      "info": {"attack": 6, "magic": 2, "defense": 7}} for i in range(1, size + 1)}
    path.write_text(json.dumps({"version": patch + ".1", "data": data}))
    return path


def rows(game, league, patch="16.9"):
    for i in range(10):
        yield dict(gameid=str(game), league=league, game="1", patch=patch, date="2026-04-01 12:00:00",
                   datacompleteness="complete", first_pick_side="BLUE", pickrole1="TOP", side="Blue" if i < 5 else "Red",
                   teamname="Sun" if i < 5 else "Moon", position=["top","jng","mid","bot","sup"][i % 5],
                   champion=f"Champion {i+1}", result=str(int(i < 5)), golddiffat15="42" if i == 0 else "",
                   **{f"pick{j}": f"C{j + 5*(i//5)}" for j in range(1, 6)},
                   **{f"ban{j}": f"C{10 + j + 5*(i//5)}" for j in range(1, 6)})


def source(folder, records):
    path = folder / "fixture.csv"
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=next(rows(1, "LCK")))
        writer.writeheader()
        writer.writerows(records)
    return OraclesElixirAdapter([path])


def test_provider_patch_versions_map_to_calendar_year_domain():
    assert normalize_source_patch("16.24.1") == "26.24"
    assert normalize_source_patch("26.24") == "26.24"
    assert normalize_source_patch("27.1.12") == "27.01"


def test_leaguepedia_adapter_uses_specific_quarantine_reasons(tmp_path):
    catalog = Catalog([edition(tmp_path, "27.1")])
    row = {
        "GameId": "leaguepedia-series_1",
        "League": "LCK",
        "Patch": "27.01",
        "DateTime UTC": "2026-04-01T12:00:00Z",
        "GameNumber": "1",
        "Team1": "Team Blue",
        "Team2": "Team Red",
        "Winner": "1",
        "FirstPickSide": "BLUE",
    }
    for side in (1, 2):
        for slot in range(1, 6):
            row[f"Team{side}Pick{slot}"] = f"C{(side - 1) * 5 + slot}"
            row[f"Team{side}Role{slot}"] = ROLES[slot - 1]
            row[f"Team{side}Ban{slot}"] = f"C{10 + (side - 1) * 5 + slot}"
    missing_patch = {**row, "GameId": "leaguepedia-series_2", "Patch": ""}
    unknown_champion = {**row, "GameId": "leaguepedia-series_3", "Team1Pick1": "Unknown Champion"}
    invalid_game_number = {**row, "GameId": "leaguepedia-series_4", "GameNumber": "0"}
    path = tmp_path / "leaguepedia.json"
    path.write_text(json.dumps([row, missing_patch, unknown_champion, invalid_game_number]))

    records = list(LeaguepediaAdapter(path).records(catalog))

    assert isinstance(records[0], Match)
    assert [record.reason for record in records[1:] if isinstance(record, Quarantine)] == [
        "MISSING_PATCH",
        "CHAMPION_NOT_IN_PATCH",
        "INVALID_DRAFT_OR_MATCH",
    ]


def test_pa42(tmp_path):
    leagues = (*LEAGUES, "LCK CL", "LCKC", "LDL", "ERL", "NACL", "LFL", "PRM", "SL", "LVP",
               "LCK academy", "LCS Challengers", "Youth", "CBLOL", "PCS", "VCS", "LJL", "LLA",
               "TCL", "LCO", "LTA South", "LCK Spring", "")
    records = [r for league in leagues for r in rows("g"+league, league)]
    for i, bad in enumerate([{"datacompleteness": "partial"}, {"patch": ""}, {"patch":"16.x"},
                             {"position":"sup"}, {"champion":"unverified"}, {"result":"0"},
                             {"side":"Other"}, {"champion":"C2"}, {"golddiffat15":"nan"}]):
        group = list(rows(i, "LCK"))
        group[0].update(bad)
        records.extend(group)
    records.extend(list(rows("short", "LCK"))[:-1])
    catalog = Catalog([edition(tmp_path, "16.9")])
    results = list(source(tmp_path, records).records(catalog))
    assert sorted(m.league for m in results if isinstance(m, Match)) == sorted(LEAGUES)
    assert Counter(m.reason for m in results if isinstance(m, Quarantine)) == {
        "ACADEMY_OR_TIER2_EXCLUDED": 12, "NON_TIER1_LEAGUE": 10, "INCOMPLETE_OR_INVALID_MATCH": 10}


def test_order_and_missingness(tmp_path):
    records = list(rows("one", "LEC"))
    for r in rows("two", "LEC"):
        records.append({k: "" if k.startswith("pick") else v for k, v in r.items()})
    db = tmp_path / "kb"
    build_kb(db, Catalog([edition(tmp_path, "16.9")]), [source(tmp_path, records)])
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT DISTINCT patch_id,game_date_utc,license_tag FROM kb_pro_matches").fetchall() == [
            ("26.09", "2026-04-01T12:00:00Z", "NON_COMMERCIAL_RESEARCH_ONLY")]
        assert conn.execute("SELECT count(*) FROM kb_pro_draft_actions WHERE action_type='BAN'").fetchone()[0] == 20
        assert conn.execute("SELECT champion_id FROM kb_pro_draft_actions WHERE blind_status='BLIND'").fetchall() == [("C1",)]
        assert conn.execute("SELECT count(*) FROM kb_pro_draft_actions WHERE blind_status='UNKNOWN' AND action_type='PICK'").fetchone()[0] >= 10
        for table in ("kb_pro_matches","kb_champion_summary","kb_pairwise_matchup","kb_pairwise_synergy"):
            with pytest.raises(sqlite3.IntegrityError):
                conn.execute(f"UPDATE {table} SET league='LCK CL'")


def test_grid_and_cargo(tmp_path):
    catalog = Catalog([edition(tmp_path, "16.9")])
    path = tmp_path / "grid.json"
    actions = [dict(turn=i+1, team_id="red" if i in (1,2,5,6,9) else "blue", type="pick",
                    champion_name=f"C{j}") for i,j in enumerate([1,6,7,2,3,8,9,4,5,10])]
    roles = {f"C{i+1}": ROLES[i % 5] for i in range(10)}
    game = dict(game_id="secret", game_number=1, patch="16.9.1", team_blue="blue", team_red="red",
                outcome_valid=True, draft_complete=True, winner_team_id="blue", as_of="2026-04-01",
                draft_actions=actions, roles=roles)
    path.write_text(json.dumps({"series": [dict(series_id="s1", admitted=True, tournament_id="t",
                                            released_at="2026-04-02", maps=[game])]}))
    for mapping in ({}, {"t":"ERL"}):
        assert next(GridAdapter(path, mapping).records(catalog)).reason == "UNMAPPED_OR_NON_TIER1_LEAGUE"
    assert next(GridAdapter(path, {"s1":"LCK"}).records(catalog)).license_tag == "GRID_AUTHORIZED_LOCAL"
    cargo = dict(GameId="game", League="LCS", Patch="16.09", DateTime_UTC="2026-04-01", Winner="1",
                 Team1="Sun", Team2="Moon")
    for i in range(10):
        cargo[f"Team{i//5+1}Pick{i%5+1}"] = f"C{i+1}"
        cargo[f"Team{i//5+1}Role{i%5+1}"] = ROLES[i%5]
    path.write_text(json.dumps({"cargoquery":[{"title": cargo}, {"title": cargo | {"League":"LFL"}}]}))
    match, excluded = LeaguepediaAdapter(path).records(catalog)
    assert match.license_tag == "CC_BY_SA_3_0" and match.winner_side == "BLUE"
    assert excluded.reason == "ACADEMY_OR_TIER2_EXCLUDED"
    other = source(tmp_path, rows(1, "LCS"))
    receipt = build_kb(tmp_path / "overlap", catalog, [other, LeaguepediaAdapter(path)], synthetic=True)
    assert receipt["total_matches"] == 0 and receipt["quarantined"] == 3


def test_cli_guard(tmp_path):
    result = subprocess.run([sys.executable, "scripts/build_tier1_kb.py", "--output", str(Path.cwd()),
                             "--ddragon", str(edition(tmp_path, "27.1"))], capture_output=True, text=True)
    assert result.returncode and "outside" in result.stderr


def test_stage2_grid_shape(tmp_path):
    from rift_oracle.scouting import _synthetic_scouting_payload
    from rift_oracle.kb_service import KbService
    from rift_oracle.kb_models import KbQuery

    series = _synthetic_scouting_payload()["series"][0]
    game = series["maps"][0]
    # Stage 2's fictional draft repeats a banned pick. Give the ban a distinct ID.
    game["draft_actions"][1]["champion_name"] = "C21"
    path = tmp_path / "sample.json"
    catalog = Catalog([edition(tmp_path, game["patch"], 21)])
    for action in game["draft_actions"]:
        action["champion_name"] = "C" + str(int(action["champion_name"][1:]))
    for players in game["p1_players"].values():
        for player in players.values():
            player["champion_name"] = "C" + str(int(player["champion_name"][1:]))
    path.write_text(json.dumps({"series": [series]}))
    adapter = GridAdapter(path, {series["series_id"]: "LCS"})
    db = tmp_path / "kb"
    build_kb(db, catalog, [adapter], synthetic=True)
    response = KbService(db).champions(KbQuery(), None)
    assert response.total_matches == 1 and response.license_tags == ["GRID_AUTHORIZED_LOCAL"]
    assert series["series_id"] not in response.model_dump_json()
    assert all(pid not in response.model_dump_json() for pid in game["p1_players"][game["team_blue"]])
    game["p1_players"][game["team_blue"]][next(iter(game["p1_players"][game["team_blue"]]))]["quarantined"] = True
    path.write_text(json.dumps({"series": [series]}))
    assert next(adapter.records(catalog)).reason == "INCOMPLETE_OR_INVALID_MATCH"


def test_cli_structural_only(tmp_path):
    target = tmp_path / "day1.sqlite"
    result = subprocess.run([sys.executable, "scripts/build_tier1_kb.py", "--output", str(target),
                             "--synthetic", "--ddragon", str(edition(tmp_path, "27.1"))],
                            capture_output=True, check=True, text=True)
    assert json.loads(result.stdout)["total_matches"] == 0
    with sqlite3.connect(target.as_uri()+"?mode=ro", uri=True) as db:
        assert db.execute("PRAGMA page_size").fetchone()[0] == 4096
        assert db.execute("PRAGMA journal_mode").fetchone()[0] == "delete"
        assert db.execute("SELECT count(*) FROM kb_champion_structural").fetchone()[0] == 20


def test_priority_independent_of_side_and_final_roles(tmp_path):
    from rift_oracle.adapters.kb.models import classify_prefix

    catalog = Catalog([edition(tmp_path, "16.9")])
    for first in ("RED", "", "BLUE"):
        group = list(rows(1, "LCK"))
        for row in group:
            row["first_pick_side"] = first
        # Final player role changes cannot rewrite the turn-time evidence.
        group[0]["position"], group[1]["position"] = "jng", "top"
        match, = source(tmp_path, group).records(catalog)
        blind = classify_prefix(match.actions)
        if first:
            assert blind["C1"] == ("BLIND" if first == "BLUE" else "RESPONSE")
            assert blind["C6"] == ("BLIND" if first == "RED" else "RESPONSE")
            assert blind["C2"] == "UNKNOWN"
        else:
            assert set(blind.values()) == {"UNKNOWN"}
            assert all(a.turn is None for a in match.actions)
