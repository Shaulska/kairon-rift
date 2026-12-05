"""Acquire the pinned LoL corpus and checkpoint a private structural preflight."""

from __future__ import annotations

import argparse
import csv
from collections import Counter, defaultdict
from collections.abc import Mapping
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
import time

from rift_oracle.adapters.grid import GridArchiveReader, GridReadError
from rift_oracle.adapters.grid import acquire

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "data_sources/grid_starter_sample_v1.json"
COMMIT = "af2355877299e99b27e247951415e6fb5a40fc82"
ARCHIVE = re.compile(r"lol/events_([0-9]{1,16})_grid\.jsonl\.zst")
CORPUS_FILES = 745
CORPUS_BYTES = 370_955_023
CATALOG_MAPS = 1741


def checkpoint(path: Path, record: dict) -> None:
    temporary = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(record, stream, separators=(",", ":"), sort_keys=True, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def pinned_catalog(tree_path: Path, sample: dict) -> dict:
    with tree_path.open("rb") as stream:
        raw = stream.read(2 * 1024**2 + 1)
    if len(raw) > 2 * 1024**2:
        raise acquire.AcquisitionError("TREE_BYTES_LIMIT")
    tree = json.loads(raw)
    if tree.get("sha") != COMMIT or tree.get("truncated") is not False:
        raise acquire.AcquisitionError("TREE_IDENTITY_MISMATCH")
    items = {}
    for blob in tree["tree"]:
        name = blob["path"]
        if not (name in sample or ARCHIVE.fullmatch(name)):
            continue
        size, sha = blob["size"], blob["sha"]
        if (name in items or blob["type"] != "blob" or blob["mode"] != "100644"
            or type(size) is not int or not 0 < size <= 8 * 1024**2 or not re.fullmatch(r"[0-9a-f]{40}", sha)):
            raise acquire.AcquisitionError("TREE_INVALID_BLOB")
        items[name] = {"path": name, "bytes": size, "git_blob_sha": sha}
    archives = {name: item for name, item in items.items() if ARCHIVE.fullmatch(name)}
    if len(archives) != CORPUS_FILES or sum(item["bytes"] for item in archives.values()) != CORPUS_BYTES:
        raise acquire.AcquisitionError("TREE_CORPUS_TOTAL_MISMATCH")
    for name, expected in sample.items():
        if items.get(name) != {key: expected[key] for key in ("path", "bytes", "git_blob_sha")}:
            raise acquire.AcquisitionError("TREE_SAMPLE_MISMATCH")
    return archives


def validate_indices(source: Path, archives: dict) -> dict:
    with acquire._target(source, "lol/series.csv").open(encoding="utf-8-sig", newline="") as stream:
        indices = [(row["series_id"], row["file"]) for row in csv.DictReader(stream)]
    expected = {ARCHIVE.fullmatch(name).group(1): name for name in archives}
    if len(indices) != CORPUS_FILES or dict(indices) != expected:
        raise acquire.AcquisitionError("SERIES_INDEX_MISMATCH")
    with acquire._target(source, "meta/games.csv").open(encoding="utf-8-sig", newline="") as stream:
        games = [row for row in csv.DictReader(stream) if row["title"].casefold() == "lol"]
    if len(games) != CATALOG_MAPS or any(row["series_id"] not in expected for row in games):
        raise acquire.AcquisitionError("MAP_CATALOG_MISMATCH")
    by_series = defaultdict(list)
    for row in games:
        by_series[row["series_id"]].append(row)
    return by_series


def acquire_one(source: Path, item: dict, receipt: Path, offline: bool = False) -> str:
    target = acquire._target(source, item["path"])
    expected = item
    if receipt.exists():
        recorded = json.loads(receipt.read_text())
        if any(recorded.get(key) != value for key, value in item.items()) or recorded.get("source_commit") != COMMIT:
            raise acquire.AcquisitionError("CHECKPOINT_SOURCE_MISMATCH")
        expected = item | {"sha256": recorded["sha256"]}
    if target.exists():
        digest = acquire.verified_sha256(target, expected)
        if digest is None:
            raise acquire.AcquisitionError("EXISTING_FILE_MISMATCH")
        status = "REUSED"
    else:
        if offline:
            raise acquire.AcquisitionError("ARCHIVE_NOT_ACQUIRED")
        for attempt in range(3):
            try:
                downloaded, digest = acquire.download_verified(source, expected, COMMIT)
                break
            except acquire.AcquisitionError as error:
                if error.code != "DOWNLOAD_FAILED" or attempt == 2:
                    raise
                time.sleep(2**attempt)
        status = "DOWNLOADED" if downloaded else "REUSED"
    if not receipt.exists():
        checkpoint(receipt, item | {"source_commit": COMMIT, "sha256": digest, "initial_status": status})
    return status


def observe_maps(session: dict, games: tuple) -> None:
    for game in games:
        if not isinstance(game, Mapping) or type(game.get("id")) not in (str, int):
            continue
        game_id = str(game["id"])
        clock = game.get("clock")
        seconds = clock.get("currentSeconds") if isinstance(clock, Mapping) else None
        if type(seconds) in (int, float) and seconds >= 0:
            session["maps_with_clock"].add(game_id)
        if game.get("started") is False or game.get("finished") is False:
            if game_id in session["winners_seen"]:
                session["winners_seen"][game_id].add(None)
            continue
        teams = game.get("teams")
        if (game.get("started") is True and game.get("finished") is True and isinstance(teams, tuple)
            and len(teams) == 2 and all(isinstance(team, Mapping) and type(team.get("won")) is bool
                                        and type(team.get("id")) in (str, int) for team in teams)):
            winners = [str(team["id"]) for team in teams if team["won"]]
            if len(winners) == 1 and str(teams[0]["id"]) != str(teams[1]["id"]):
                session["winners_seen"][game_id].add(winners[0])
            else:
                session["winners_seen"][game_id].add(None)


def inspect_archive(path: Path, name: str, digest: str) -> dict:
    series_id = ARCHIVE.fullmatch(name).group(1)
    reader = GridArchiveReader(path, source_commit=COMMIT, source_path=name)
    sessions = []
    session = None
    reasons = Counter()
    try:
        for envelope in reader.iter_envelopes():
            data = envelope.data
            if str(data.get("seriesId")) != series_id:
                reasons["SERIES_ID_MISMATCH"] += 1
                continue
            events = data.get("events")
            if not isinstance(events, tuple):
                reasons["INVALID_EVENT_LIST"] += 1
                continue
            for event in events:
                if not isinstance(event, Mapping):
                    reasons["INVALID_EVENT_OBJECT"] += 1
                    continue
                kind = event.get("type")
                if kind == "grid-started-feed":
                    session = {"ordinal": len(sessions) + 1, "start_line": envelope.line_number,
                               "end_line": None, "last_valid": None, "events": 0, "draft_events": 0,
                               "maps_with_clock": set(), "winners_seen": defaultdict(set)}
                    sessions.append(session)
                if session is None:
                    reasons["EVENT_BEFORE_START"] += 1
                    continue
                if session["end_line"] is not None:
                    reasons["EVENT_AFTER_END"] += 1
                    continue
                session["events"] += 1
                session["draft_events"] += kind in ("team-picked-character", "team-banned-character")
                state = event.get("seriesState")
                if isinstance(state, Mapping):
                    if "valid" in state:
                        value = state["valid"]
                        session["last_valid"] = value if type(value) is bool else None
                    if isinstance(state.get("games"), tuple):
                        observe_maps(session, state["games"])
                if kind == "grid-ended-feed":
                    session["end_line"] = envelope.line_number
    except GridReadError:
        pass
    stats = reader.stats
    if stats.compressed_sha256 != f"sha256:{digest}":
        raise acquire.AcquisitionError("SOURCE_CHANGED_DURING_PROCESSING")
    for segment in sessions:
        segment["maps_with_clock"] = sorted(segment["maps_with_clock"])
        segment["winner_observations"] = {
            game: next(iter(winners)) for game, winners in segment.pop("winners_seen").items()
            if len(winners) == 1 and None not in winners
        }
        if segment["end_line"] is None:
            status = "MISSING_END"
        elif segment["last_valid"] is True:
            status = "VALID_ENDED"
        elif segment["last_valid"] is False:
            status = "INVALID"
        else:
            status = "VALIDITY_UNKNOWN"
        segment["status"] = status
    if not stats.completed:
        status = "READ_FAILED"
    elif reasons or not any(segment["status"] == "VALID_ENDED" for segment in sessions):
        status = "EXCLUDED"
        if not sessions:
            reasons["MISSING_START"] += 1
    elif any(segment["status"] != "VALID_ENDED" for segment in sessions):
        status = "COMPLETE_WITH_EXCLUDED_SESSIONS"
    else:
        status = "COMPLETE"
    return {"status": status, "reader": asdict(stats), "sessions": sessions, "reasons": dict(reasons)}


def process_one(source: Path, item: dict, directory: Path, processor: str) -> tuple[dict, bool]:
    series_id = ARCHIVE.fullmatch(item["path"]).group(1)
    integrity = acquire._target(directory, f"integrity/{series_id}.json")
    acquire_one(source, item, integrity, offline=True)
    digest = json.loads(integrity.read_text())["sha256"]
    receipt = acquire._target(directory, f"series/{series_id}.json")
    identity = {"source_commit": COMMIT, "source_path": item["path"], "sha256": digest, "processor_sha256": processor}
    if receipt.exists():
        record = json.loads(receipt.read_text())
        if all(record.get(key) == value for key, value in identity.items()):
            return record, True
    path = acquire._target(source, item["path"])
    record = inspect_archive(path, item["path"], digest) | identity
    checkpoint(receipt, record)
    return record, False


def screening_counts(record: dict, maps: list[dict]) -> Counter:
    valid = {str(session["ordinal"]): session for session in record["sessions"] if session["status"] == "VALID_ENDED"}
    counts = Counter(draft_events=sum(session["draft_events"] for session in valid.values()))
    for row in maps:
        session = valid.get(row["session"])
        if session is None or row["session_valid"].casefold() != "true":
            continue
        counts["catalog_maps_in_valid_ended_sessions"] += 1
        if row["game_id"] in session["maps_with_clock"]:
            counts["maps_with_observed_game_clock"] += 1
        winner = session["winner_observations"].get(row["game_id"])
        if row["finished"].casefold() == "true" and winner is not None and winner == row["winner_team_id"]:
            counts["maps_with_source_corroborated_winner"] += 1
    return counts


def run(args, source: Path, directory: Path) -> int:
    sample, _ = acquire._manifest(SAMPLE)
    if sample["source_commit"] != COMMIT:
        raise acquire.AcquisitionError("SAMPLE_COMMIT_MISMATCH")
    sample_files = {item["path"]: item for item in sample["files"]}
    for name, item in sample_files.items():
        if acquire.verified_sha256(acquire._target(source, name), item) is None:
            raise acquire.AcquisitionError("VERIFY_SAMPLE_FIRST")
    archives = pinned_catalog(args.tree, sample_files)
    maps = validate_indices(source, archives)
    start = time.monotonic()
    if args.mode == "acquire":
        counts = Counter()
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            jobs = {pool.submit(acquire_one, source, item | sample_files.get(name, {}),
                     acquire._target(directory, f"integrity/{ARCHIVE.fullmatch(name).group(1)}.json")):
                    name for name, item in sorted(archives.items())}
            for index, job in enumerate(as_completed(jobs), 1):
                try:
                    counts[job.result()] += 1
                except acquire.AcquisitionError as error:
                    counts[error.code] += 1
                if index % 100 == 0:
                    print(json.dumps({"archives_checked": index, "counts": counts}), flush=True)
        verified = counts["DOWNLOADED"] + counts["REUSED"]
        report = {"verified_archives": verified, "counts": counts, "expected_archives": CORPUS_FILES,
                  "expected_archive_bytes": CORPUS_BYTES, "catalog_map_rows": sum(map(len, maps.values())),
                  "seconds": round(time.monotonic() - start, 3)}
        checkpoint(directory / "acquisition-summary.json", report)
        print(json.dumps(report, sort_keys=True))
        return 0 if verified == CORPUS_FILES else 1

    processor_inputs = [Path(__file__), Path(acquire.__file__), *[Path(acquire.__file__).with_name(name)
                         for name in ("reader.py", "envelopes.py")]]
    processor = hashlib.sha256(b"\0".join(path.read_bytes() for path in processor_inputs)).hexdigest()
    selected = {name: item for name, item in archives.items() if not args.pilot or name in sample_files}
    counts, sessions, reasons, read_stops, screening = Counter(), Counter(), Counter(), Counter(), Counter()
    eof = reused = envelopes = expanded_bytes = 0
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        jobs = {pool.submit(process_one, source, item | sample_files.get(name, {}), directory, processor): name
                for name, item in sorted(selected.items())}
        for index, job in enumerate(as_completed(jobs), 1):
            name = jobs[job]
            series_id = ARCHIVE.fullmatch(name).group(1)
            try:
                record, reused_one = job.result()
            except acquire.AcquisitionError as error:
                counts[error.code] += 1
                continue
            counts[record["status"]] += 1
            reasons.update(record["reasons"])
            read_stops[record["reader"]["stop_reason"]] += 1
            sessions.update(session["status"] for session in record["sessions"])
            reused += reused_one
            eof += record["reader"]["completed"]
            envelopes += record["reader"]["envelopes_yielded"]
            expanded_bytes += record["reader"]["expanded_bytes"]
            if record["status"] in ("COMPLETE", "COMPLETE_WITH_EXCLUDED_SESSIONS"):
                screening.update(screening_counts(record, maps.get(series_id, [])))
            if index % 100 == 0:
                print(json.dumps({"archives_processed": index, "eof": eof, "counts": counts}), flush=True)
    report = {"selected_archives": len(selected), "eof_archives": eof, "reused_checkpoints": reused,
              "statuses": counts, "session_statuses": sessions, "observation_reasons": reasons, "read_stops": read_stops,
              "envelopes": envelopes, "expanded_bytes": expanded_bytes,
              "structural_screening": screening,
              "training_eligibility": "NOT_ADMITTED", "workers": args.workers,
              "seconds": round(time.monotonic() - start, 3)}
    checkpoint(directory / ("pilot-summary.json" if args.pilot else "processing-summary.json"), report)
    print(json.dumps(report, sort_keys=True))
    return 0 if eof + counts["READ_FAILED"] == len(selected) else 1


def main() -> int:
    import fcntl

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("acquire", "process"))
    parser.add_argument("--source", type=Path, default=ROOT.parent / "stl-hackathon-2026-grid-starter")
    parser.add_argument("--tree", type=Path, required=True, help="Private copy of the pinned recursive GitHub tree JSON")
    parser.add_argument("--workers", type=int, required=True, choices=range(1, 9))
    parser.add_argument("--pilot", action="store_true", help="Process only the three fixed regression archives")
    args = parser.parse_args()
    try:
        source = acquire._external_destination(args.source, ROOT)
        directory = acquire._target(source, "kairon-stage01-v016")
        directory.mkdir(mode=0o700, exist_ok=True)
        with acquire._target(directory, "run.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            for subdirectory in ("integrity", "series"):
                acquire._target(directory, subdirectory).mkdir(mode=0o700, exist_ok=True)
            return run(args, source, directory)
    except acquire.AcquisitionError as error:
        print(json.dumps({"status": "FAILED", "code": error.code}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
