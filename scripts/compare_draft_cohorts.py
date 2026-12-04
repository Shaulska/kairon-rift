"""Reproduce the two-patch draft evidence report from the project root."""
import argparse
from collections import Counter
import csv
import hashlib
import io
import json
from pathlib import Path
import sys

from rift_oracle.draft_cohort import compare, utc


ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT))


def inventory_by_patch(series, games, *, reference, pinned):
    """Discover completed candidate maps using final metadata only."""
    reference_rows = [row for row in series if row["series_id"] == reference]
    if len(reference_rows) != 1 or not all(reference_rows[0][key] for key in ("event", "stage")):
        raise ValueError("Unresolved event or stage.")
    ref = reference_rows[0]
    segment = {row["series_id"] for row in series
               if (row["event"], row["stage"]) == (ref["event"], ref["stage"])}
    by_patch = {}
    seen = set()
    for row in games:
        if row["title"] != "lol" or row["series_id"] not in segment:
            continue
        if row["finished"].lower() != "true" or row["session_valid"].lower() != "true":
            continue
        key = row["series_id"], row["session"], row["game_id"]
        if key in seen or not all(key) or not row["patch"]:
            raise ValueError("Unresolved candidate map identity or patch.")
        seen.add(key)
        bucket = by_patch.setdefault(row["patch"], {
            "completed_valid_maps": 0, "maps_in_pinned_feeds": 0, "date_range_utc": [],
        })
        bucket["completed_valid_maps"] += 1
        bucket["maps_in_pinned_feeds"] += row["series_id"] in pinned
        bucket["date_range_utc"].append(utc(row["started_at"]).date().isoformat())
    for bucket in by_patch.values():
        dates = bucket["date_range_utc"]
        bucket["date_range_utc"] = [min(dates), max(dates)]
    return {"segment_series": len(segment), "segment_pinned_series": len(segment & pinned),
            "patches": by_patch}


def grid_coverage():
    from rift_oracle.adapters.grid import GridArchiveReader
    from scripts.check_grid_coaching import DRAFT, FEED, MANIFEST_HASH, SERIES, TARGET, load_inputs, replay
    from scripts.check_grid_reconstruction import verify_file

    inputs = load_inputs()
    path, revision, entry, refs = inputs
    manifest_bytes = (ROOT / "data_sources/grid_starter_sample_v1.json").read_bytes()
    if hashlib.sha256(manifest_bytes).hexdigest() != MANIFEST_HASH:
        raise ValueError("Unpinned manifest.")
    manifest = json.loads(manifest_bytes)
    source_dir = path.parents[1]
    tables = {}
    for file in manifest["files"]:
        checked = verify_file(source_dir, file["path"], file)
        if file["path"] in ("lol/series.csv", "meta/games.csv"):
            data = checked.read_bytes()
            if hashlib.sha256(data).hexdigest() != file["sha256"]:
                raise ValueError("Metadata changed.")
            tables[file["path"]] = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
    report = inventory_by_patch(
        tables["lol/series.csv"], tables["meta/games.csv"], reference=SERIES,
        pinned=set(manifest["selection"]["series_ids"]),
    )

    # The existing historical gate authenticates the exact map and ordered action identities.
    _, checked_counts = replay(inputs)
    game_patches = {game["game_id"]: game["patch"] for game, _ in refs.values()}
    selected_ids = set(game_patches)
    earlier_player_roles = set()
    picks = Counter()
    picks_after_any_role = Counter()
    reader = GridArchiveReader(path, revision, FEED)
    for envelope in reader.iter_envelopes():
        for event in envelope.to_dict()["events"]:
            games = event.get("seriesState", {}).get("games", [])
            if event["type"] == DRAFT[0]:
                game_id = games[0]["id"]  # replay verified the unique game at each draft action
                if game_id in selected_ids:
                    patch = game_patches[game_id]
                    picks[patch] += 1
                    picks_after_any_role[patch] += game_id in earlier_player_roles
            for game in games:
                game_id = game.get("id")
                if game_id in selected_ids and any(
                    p.get("roles") for team in game.get("teams", []) for p in team.get("players", [])
                ):
                    earlier_player_roles.add(game_id)

    if not reader.stats.completed or reader.stats.compressed_sha256 != "sha256:" + entry["sha256"]:
        raise ValueError("Archive changed.")
    if sum(picks.values()) != 10 * len(TARGET) or checked_counts["terminal_actions_corroborated"] != 20 * len(TARGET):
        raise ValueError("Ordered draft coverage changed.")
    ordered_maps = Counter(game_patches.values())
    for patch, bucket in report["patches"].items():
        bucket.update(
            admitted_ordered_maps=ordered_maps[patch], picks_in_admitted_drafts=picks[patch],
            picks_after_any_player_roles_field=picks_after_any_role[patch],
            eligible_role_picks=None, classifiable_picks=None, blind_pick_percent=None,
            ambiguous=None, unknown=None, classification_coverage_percent=None,
        )
    return {
        **report, "evidence_kind": "RETROSPECTIVE_SOURCE_INVENTORY", "role": "MID",
        "status": "PRO_ROLE_COMPARISON_NOT_ADMITTED",
        "segment": f"exact event and stage of manifest series {SERIES}",
        "snapshot_commit": revision, "manifest_sha256": MANIFEST_HASH,
        "cutoff": "immutable archive snapshot; historical TEAM availability unverified",
        "reason": "No admitted pick-time role attribution across the two patch populations.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="source", required=True)
    synthetic = modes.add_parser("synthetic", help="Compare fictional, point-in-time role evidence.")
    synthetic.add_argument("--side", choices=("BLUE", "RED"))
    synthetic.add_argument("--priority", choices=("FIRST", "SECOND"))
    synthetic.add_argument("--champion", help="Restrict the role cohort to one fictional champion ID.")
    synthetic.add_argument("--cutoff", help="Include maps available by this timestamp with UTC offset.")
    modes.add_parser("grid", help="Audit the pinned local pro segment and report role-evidence coverage.")
    args = parser.parse_args()
    if args.source == "grid":
        try:
            report = grid_coverage()
        except Exception:
            # Source errors may contain restricted field values. Emit only an aggregate status.
            print(json.dumps({"status": "SOURCE_VERIFICATION_FAILED"}))
            return 2
        print(json.dumps(report, sort_keys=True, indent=2))
        return 0
    data = (ROOT / "fixtures/synthetic/draft_cohort_v1.json").read_bytes()
    try:
        report = compare(json.loads(data), cutoff=args.cutoff, side=args.side, priority=args.priority, champion=args.champion)
    except ValueError as error:
        parser.error(str(error))
    report["fixture_sha256"] = hashlib.sha256(data).hexdigest()
    print(json.dumps(report, sort_keys=True, indent=2))


if __name__ == "__main__":
    raise SystemExit(main())
