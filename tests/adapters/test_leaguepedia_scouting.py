"""Leaguepedia-to-scouting conversion keeps draft evidence and source limits explicit."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
import sqlite3

from rift_oracle.adapters.kb.leaguepedia_scouting import game_numbered_rows, scouting_payload
from rift_oracle.scouting import ScoutingService, _draft_exercise, populate_scouting_db

RECEIVED = "2026-09-20T00:00:00Z"
ROLE_LABELS = ("Top", "Jungle", "Mid", "Bot", "Support")


def cargo_rows(first_picks: list[tuple[str, str, str]]) -> list[dict[str, str]]:
    """One three-map Fearless series per entry; no champion repeats inside a series."""
    rows = []
    base = datetime(2026, 9, 1, tzinfo=UTC)
    for series, leads in enumerate(first_picks, 1):
        assert len(set(leads)) == 3
        for game, lead in enumerate(leads, 1):
            started = base + timedelta(days=series, hours=game)
            row = {
                "GameId": f"League/2026 Spring/Series {series}_{game}",
                "DateTime UTC": started.isoformat().replace("+00:00", "Z"),
                "GameLengthMinutes": "30",
                "Patch": "16.24",
                "League": "League of Legends Champions Korea",
                "DraftTeam1": "Alpha",
                "DraftTeam2": "Beta",
                "DraftWinner": "1",
                "SwitchedSides": "true" if game == 2 else "false",
            }
            for side in (1, 2):
                for slot in range(1, 6):
                    row[f"Team{side}Pick{slot}"] = (
                        lead if side == 1 and slot == 1 else f"S{series}G{game}T{side}P{slot}"
                    )
                    row[f"Team{side}Role{slot}"] = ROLE_LABELS[slot - 1]
                    row[f"Team{side}Ban{slot}"] = f"S{series}G{game}T{side}B{slot}"
            rows.append(row)
    return rows


def test_first_pick_access_partitions_previously_spent_banned_taken_and_unknown():
    rows, selected = [], {}
    for series in ("open", "banned", "taken", "spent", "missing", "conflict"):
        for game in (1, 2):
            if series == "missing" and game == 1:
                continue
            selected[series, 1, str(game)] = game
            for turn in range(1, 21):
                is_pick = 7 <= turn <= 12 or turn >= 17
                target = (game == 1 and series in ("spent", "conflict") and turn == 7) or (
                    game == 2 and turn == {"open": 8, "banned": 4, "taken": 7, "conflict": 8}.get(series)
                )
                rows.append(dict(
                    series_id=series, session=1, game_id=str(game), turn=turn,
                    team_id="home" if turn % 2 == 0 else "away",
                    action_type="pick" if is_pick else "ban", released_at=f"2026-09-0{game}",
                    champion_name="Rumble" if target else f"other-{game}-{turn}",
                ))
    game = dict(game_number=2, maps=6, top_picks=[{"champion_name": "Rumble"}], opening_access=[])
    _draft_exercise("home", selected, rows, [game])
    assert game["opening_access"] == [dict(
        champion_name="Rumble", open_maps=1, picked_when_open=1, prior_pick=1, banned=1, taken=1, unknown=2,
        first_team_pick=1, b1_first=0, b1_open=0, b1_picked=0,
    )]
    assert "recall" not in game  # Same-release drafts are not earlier training examples.


def later_game_rows() -> list[dict[str, str]]:
    return cargo_rows([("EarlyChamp", "LaterChamp", f"Filler{series}") for series in range(1, 13)])


def build_archive(path: Path, rows: list[dict[str, str]]) -> Path:
    payload = scouting_payload(rows, retrieved_at_utc=RECEIVED)
    with sqlite3.connect(path) as conn:
        populate_scouting_db(conn, payload, corpus_sha256=payload["corpus_sha256"])
    return path


def opening_rows():
    leads = ["Rumble"] * 6 + ["Jayce"] * 3 + ["Gwen"] * 2 + ["Ornn"]
    rows = cargo_rows([(lead, "Sylas", "Ahri") for lead in leads])
    for i in range(6, 11):
        rows[i * 3]["Team2Ban1"] = "Rumble"
    rows[11 * 3]["Team1Ban1"] = "Rumble"  # Neither opposing ban nor unbanned.
    for i in (0, 1, 6, 7, 8):
        rows[i * 3 + 1]["DraftWinner"] = "2"
    return rows


def test_opening_ban_pairs_only_eligible_results_and_later_reported_top_picks(tmp_path):
    path = build_archive(tmp_path / "branches.sqlite", opening_rows())
    service = ScoutingService(path)
    assert not service.profile("team-alpha", "2026-09-19T23:59:59Z")["access_findings"]
    key = "1:ban:Rumble"
    finding = service.profile("team-alpha", RECEIVED)["access_findings"][key]
    assert "Jayce 3/5 vs 0/6, Gwen 2/5 vs 0/6" in finding["summary"]
    assert finding["denominator"] == 11
    assert "2–3 vs 4–2" in finding["caveat"]
    assert "Option for Game 1" in finding["suggested_assumption"]

    # Late bans cannot explain an earlier top pick. Game 2 has an independent denominator.
    rows = opening_rows()
    late = rows[6 * 3]
    late["Team2Ban1"], late["Team2Ban4"] = late["Team2Ban4"], late["Team2Ban1"]
    rows[7 * 3]["Team1Role1"] = "Mid"
    rows[9 * 3 + 1]["_kairon_retrieved_at_utc"] = "2026-10-01T00:00:00Z"
    path = build_archive(tmp_path / "partial.sqlite", rows)
    with sqlite3.connect(path) as db:
        db.execute("UPDATE team_maps SET outcome_valid = 0 WHERE game_id LIKE '% 9_2'")
    service = ScoutingService(path)
    partial = service.profile("team-alpha", RECEIVED)["access_findings"][key]
    assert "Gwen 2/3 vs 0/6, Jayce 1/3 vs 0/6" in partial["summary"]
    assert "1–2 vs 4–2" in partial["caveat"]
    assert "Small sample" in partial["suggested_assumption"]
    assert "Option" not in partial["suggested_assumption"]
    assert partial["finding_id"] != finding["finding_id"]


def test_leaguepedia_rows_build_game_numbered_archive_and_plan_finding(tmp_path):
    rows = later_game_rows()
    numbered_rows = game_numbered_rows(rows)
    assert [row["GameNumber"] for row in numbered_rows[:3]] == ["1", "2", "3"]
    assert numbered_rows[0]["SeriesId"] == numbered_rows[2]["SeriesId"]
    payload = scouting_payload(rows, retrieved_at_utc=RECEIVED)
    assert payload["source_mode"] == "LEAGUEPEDIA_ARCHIVE"
    assert len(payload["series"]) == 12
    first, switched = payload["series"][0]["maps"][:2]
    assert [row["game_number"] for row in payload["series"][0]["maps"]] == [1, 2, 3]
    assert switched["team_blue"] == "team-beta"
    assert switched["draft_actions"][0]["team_id"] == "team-alpha"
    assert switched["draft_actions"][0]["side"] == "red"
    assert switched["reported_roles"]["team-alpha"]["LaterChamp"] == "TOP"
    assert (first["as_of"], first["released_at"]) == ("2026-09-02T01:00:00Z", "2026-09-02T01:30:00Z")
    assert first["source_received_at"] == RECEIVED
    assert payload["excluded_counts"] == {}

    service = ScoutingService(build_archive(tmp_path / "leaguepedia-scouting.sqlite", rows))
    archive_index = service.list_teams()
    assert archive_index["source_mode"] == "LEAGUEPEDIA_ARCHIVE"
    assert archive_index["teams"][0]["map_count"] == 36
    assert archive_index["default_as_of"] >= "2026-09-20T00:00:00.000000Z"
    before_first_receipt = service.build_profile("team-alpha", "2026-09-19T04:00:00Z", patch="26.24")
    at_first_receipt = service.build_profile("team-alpha", RECEIVED, patch="26.24")
    assert before_first_receipt["eligible_team_maps"] == 0
    assert at_first_receipt["eligible_team_maps"] == 36

    profile = service.build_profile("team-alpha", "2026-09-22T00:00:00Z", patch="26.24")
    adaptation = profile["series_adaptation"]
    assert adaptation["complete_draft_maps"] == 36
    second = adaptation["games"][1]
    assert second["recall"]["earlier_maps"] == 11
    assert "LaterChamp" in second["recall"]["actual_picks"]
    exact = profile["access_findings"]["2:LaterChamp"]
    assert "12/12 overall" in exact["summary"] and "team pick · 12/12" in exact["summary"]
    assert exact["denominator"] == 12 and exact["finding_id"].startswith("scout:v2:")
    assert second["opening_access"][0]["open_maps"] == 12
    assert second["opening_access"][0]["picked_when_open"] == 12
    assert all(game["recall"] is None for game in before_first_receipt["series_adaptation"]["games"])
    assert adaptation["complete_draft_series"] == 12
    assert [(game["maps"], game["series"]) for game in adaptation["games"]] == [(12, 12)] * 3 + [(0, 0)] * 2
    assert second["top_picks"][0] == {
        "champion_name": "LaterChamp", "count": 12, "share": 1.0,
        "k_picked": 12, "n_open": 12, "n_total": 12, "unknown_count": 0, "first_turn_k": 12,
        "pick_when_open_rate": 1.0, "access_exclusions": {"prior_pick": 0, "banned": 0, "taken": 0},
    }
    assert profile["objectives"]["team"]["first_dragon"]["known_denominator"] == 0
    assert profile["spatial"]["team"]["observed_maps"] == 0
    assert all(episode["episode_ref"].startswith("leaguepedia:") for episode in profile["episodes"])

    pools = profile["role_pools"]
    assert (pools["evidence_basis"], pools["resolved_picks"], pools["unresolved_picks"]) == ("OBSERVED_DRAFT", 180, 0)
    findings = {finding["axis"]: finding for finding in profile["decision_findings"]}
    assert set(findings) == {"ROLE_POOL_BLIND", "SERIES_ADAPTATION"}
    assert findings["ROLE_POOL_BLIND"]["evidence_basis"] == "OBSERVED_DRAFT"
    assert "GRID" not in findings["ROLE_POOL_BLIND"]["caveat"]
    assert "LaterChamp in 0/12 Game 1 maps (0.0%) and 12/24 maps in Games 2–5 (50.0%" in findings["SERIES_ADAPTATION"]["summary"]


def test_series_adaptation_is_withheld_when_map_order_can_explain_it(tmp_path):
    # Two of three maps are later maps, so an even spread still puts most picks there.
    even = cargo_rows([
        tuple("FlexChamp" if game == series % 3 else f"S{series}Lead{game}" for game in range(3))
        for series in range(12)
    ])
    # Six later picks and no Game 1 pick look like a pattern but occur by chance in 9% of such samples.
    short_run = later_game_rows()[:18]
    for name, rows in (("even", even), ("short", short_run)):
        service = ScoutingService(build_archive(tmp_path / f"{name}.sqlite", rows))
        profile = service.build_profile("team-alpha", "2026-09-22T00:00:00Z")
        assert [finding["axis"] for finding in profile["decision_findings"]] == ["ROLE_POOL_BLIND"]


def test_incomplete_reported_roles_stay_unresolved(tmp_path):
    rows = later_game_rows()
    rows[0]["Team1Role5"] = "Top"
    service = ScoutingService(build_archive(tmp_path / "roles.sqlite", rows))
    pools = service.build_profile("team-alpha", "2026-09-22T00:00:00Z")["role_pools"]
    assert (pools["resolved_picks"], pools["unresolved_picks"]) == (175, 5)


def test_grid_store_without_receipt_columns_still_serves_profiles(tmp_path):
    payload = scouting_payload(later_game_rows(), retrieved_at_utc=RECEIVED)
    legacy_db = tmp_path / "legacy-grid-scouting.sqlite"
    with sqlite3.connect(legacy_db) as conn:
        populate_scouting_db(conn, {**payload, "source_mode": "LOCAL_GRID_ARCHIVE"}, corpus_sha256=payload["corpus_sha256"])
        receipt_indexes = [
            row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='index' AND sql LIKE '%source_received_at%'")
        ]
        for index_name in receipt_indexes:
            conn.execute(f'DROP INDEX "{index_name}"')
        for table in ("team_maps", "role_picks", "draft_actions"):
            conn.execute(f"ALTER TABLE {table} DROP COLUMN source_received_at")
    profile = ScoutingService(legacy_db).build_profile("team-alpha", "2026-09-22T00:00:00Z", patch="26.24")
    assert profile["source_mode"] == "LOCAL_GRID_ARCHIVE"
    assert profile["series_adaptation"]["complete_draft_maps"] == 36
