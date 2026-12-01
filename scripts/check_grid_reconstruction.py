"""Manifest-bound GRID reconstruction gate; emit aggregates, never source records.

This is an OFFLINE/LOCAL verification tool by default. The optional --acquire
flag delegates all network and source-license handling to the existing pinned
acquisition utility. Neither mode grants canonical or historical TEAM admission.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import stat
from typing import Any


SOURCE_REPO = "cloud9esports/stl-hackathon-2026-grid-starter"
HEX_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
HEX_COMMIT = re.compile(r"[0-9a-f]{40}\Z")
SERIES_ID = re.compile(r"[0-9]{1,16}\Z")
CHUNK = 64 * 1024


class VerificationError(ValueError):
    """Non-disclosing, stable error code; no private paths or event values."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def load_selection(manifest_path: Path) -> tuple[str, dict[str, dict[str, Any]]]:
    """Select only immutable manifests with complete pinned LoL feed references."""
    try:
        with manifest_path.open("rb") as stream:
            raw = stream.read(256 * 1024 + 1)
        if len(raw) > 256 * 1024:
            raise VerificationError("MANIFEST_TOO_LARGE")
        def unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
            record = {}
            for key, value in pairs:
                if key in record:
                    raise VerificationError("INVALID_MANIFEST")
                record[key] = value
            return record
        manifest = json.loads(raw, object_pairs_hook=unique)
    except (OSError, UnicodeError, ValueError, TypeError, RecursionError) as exc:
        if isinstance(exc, VerificationError):
            raise
        raise VerificationError("INVALID_MANIFEST") from None
    if not isinstance(manifest, dict) or manifest.get("repository") != SOURCE_REPO:
        raise VerificationError("INVALID_MANIFEST")
    commit = manifest.get("source_commit")
    if not isinstance(commit, str) or not HEX_COMMIT.fullmatch(commit):
        raise VerificationError("INVALID_MANIFEST")
    selected = manifest.get("selection", {}).get("series_ids") if isinstance(manifest.get("selection"), dict) else None
    files = manifest.get("files")
    if not isinstance(selected, list) or not selected or not isinstance(files, list):
        raise VerificationError("INVALID_MANIFEST")
    if any(type(s) is not str or not SERIES_ID.fullmatch(s) for s in selected) or len(set(selected)) != len(selected):
        raise VerificationError("INVALID_MANIFEST")
    if len(selected) > 16 or len(files) > 64:
        raise VerificationError("INVALID_MANIFEST")
    found: dict[str, dict[str, Any]] = {}
    expected_paths = {f"lol/events_{series}_grid.jsonl.zst": series for series in selected}
    expected_paths["LICENSE.md"] = "license"
    for entry in files:
        if not isinstance(entry, dict):
            raise VerificationError("INVALID_MANIFEST")
        name = entry.get("path")
        if not isinstance(name, str):
            raise VerificationError("INVALID_MANIFEST")
        if name not in expected_paths:
            continue
        if name in found:
            raise VerificationError("INVALID_MANIFEST")
        size, digest = entry.get("bytes"), entry.get("sha256")
        if type(size) is not int or not 0 < size <= 8 * 1024**2:
            raise VerificationError("INVALID_MANIFEST")
        if not isinstance(digest, str) or not HEX_SHA256.fullmatch(digest):
            raise VerificationError("INVALID_MANIFEST")
        found[name] = {"bytes": size, "sha256": digest}
    if set(found) != set(expected_paths):
        raise VerificationError("MANIFEST_SELECTION_INCOMPLETE")
    return commit, found


def external_source(source_dir: Path, project_root: Path) -> Path:
    """Require a distinct tree, not a source folder embedded in the checkout."""
    try:
        resolved_project = project_root.resolve(strict=True)
        resolved_source = source_dir.resolve(strict=True)
    except (OSError, RuntimeError):
        raise VerificationError("SOURCE_DIRECTORY_UNAVAILABLE") from None
    if not resolved_source.is_dir():
        raise VerificationError("SOURCE_DIRECTORY_UNAVAILABLE")
    if (resolved_source == resolved_project or resolved_project in resolved_source.parents
            or resolved_source in resolved_project.parents):
        raise VerificationError("SOURCE_DIRECTORY_OVERLAPS_PROJECT")
    return resolved_source


def verify_file(source_dir: Path, relative_path: str, expected: dict[str, Any]) -> Path:
    """Hash streaming bytes; reject symlinks and mismatches before parsing."""
    path = source_dir
    try:
        for part in relative_path.split("/"):
            path = path / part
            if path.is_symlink():
                raise VerificationError("SOURCE_SYMLINK_NOT_ALLOWED")
        if not stat.S_ISREG(path.stat().st_mode):
            raise VerificationError("SOURCE_FILE_UNAVAILABLE")
        digest = hashlib.sha256()
        size = 0
        with path.open("rb") as stream:
            while chunk := stream.read(CHUNK):
                size += len(chunk)
                if size > expected["bytes"]:
                    raise VerificationError("SOURCE_SIZE_MISMATCH")
                digest.update(chunk)
    except OSError:
        raise VerificationError("SOURCE_FILE_UNAVAILABLE") from None
    if size != expected["bytes"]:
        raise VerificationError("SOURCE_SIZE_MISMATCH")
    if digest.hexdigest() != expected["sha256"]:
        raise VerificationError("SOURCE_SHA256_MISMATCH")
    return path


def aggregate_reconstruction(reducer: Any) -> dict[str, Any]:
    """Project to non-reconstructive counters: NEVER return state or source IDs."""
    sections = []
    for segment in reducer.segments():
        state = segment["observed_state"]
        valid = state.get("valid") if isinstance(state, dict) else None
        flag = "TRUE" if valid is True else "FALSE" if valid is False else "UNKNOWN"
        ledger = segment["purchase_ledger"]
        phases = Counter(item["phase"] for item in segment["game_phases"])
        sections.append({
            "feed_segment_ordinal": segment["segment_ordinal"],
            "last_source_line": segment["last_processed_line"],
            "feed_end_observed": segment["feed_ended"],
            "has_observed_full_state": segment["has_observed_full_state"],
            "first_full_state_event_ordinal": segment["first_full_state_event_ordinal"],
            "duplicate_envelopes_n": segment["duplicate_envelopes_n"],
            "last_valid_source_flag": flag,
            "observed_game_state_keys_n": len(segment["game_phases"]),
            "phase_observations": dict(sorted(phases.items())),
            "accepted_events_n": segment["accepted_events_n"],
            "duplicate_events_n": segment["duplicate_events_n"],
            "purchase_events_n": len(ledger),
            "reversed_purchases_n": sum(item["reversed"] is True for item in ledger),
            "draft_events_n": segment["draft_events_n"],
            "warnings": segment["warnings"],
            "semantic_hash": segment["semantic_hash"],
        })
    return {"source_complete": reducer.source_complete,
            "segments_n": len(sections), "segments": sections,
            "historical_availability": "UNVERIFIED",
            "team_visibility": "UNVERIFIED", "canonical_gameplay": "NOT_ADMITTED"}


def main(argv: list[str] | None = None) -> int:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=root / "data_sources/grid_starter_sample_v1.json")
    parser.add_argument("--source-dir", type=Path, default=root.parent / "stl-hackathon-2026-grid-starter")
    parser.add_argument("--series-id", action="append", default=[], help="Selected series ID; repeat to check multiple")
    parser.add_argument("--acquire", action="store_true", help="Download/reverify all pinned sample files first")
    args = parser.parse_args(argv)
    try:
        commit, selection = load_selection(args.manifest)
        if args.acquire:
            from rift_oracle.adapters.grid.acquire import AcquisitionError, acquire_sample
            try:
                acquire_sample(args.source_dir, args.manifest, project_root=root)
            except AcquisitionError as exc:
                raise VerificationError("ACQUISITION_" + exc.code) from None
        source = external_source(args.source_dir, root)
        # Authenticate license and all target files before any reducer sees data.
        verify_file(source, "LICENSE.md", selection["LICENSE.md"])
        selected = args.series_id or [name[len("lol/events_"):-len("_grid.jsonl.zst")]
                                      for name in selection if name.startswith("lol/events_")]
        if len(set(selected)) != len(selected):
            raise VerificationError("DUPLICATE_SERIES_SELECTION")
        verified = []
        for series in selected:
            if type(series) is not str or not SERIES_ID.fullmatch(series):
                raise VerificationError("UNKNOWN_SERIES_SELECTION")
            path = f"lol/events_{series}_grid.jsonl.zst"
            if path not in selection:
                raise VerificationError("UNKNOWN_SERIES_SELECTION")
            verified.append((series, path, verify_file(source, path, selection[path])))
        from rift_oracle.adapters.grid import GridArchiveReader
        from rift_oracle.adapters.grid.reconstruct import reconstruct_archive
        summaries = []
        for series, source_path, path in verified:
            reader = GridArchiveReader(path, commit, source_path)
            reducer = reconstruct_archive(reader, series)
            # A source could change between preflight hashing and reader opening.
            # The reader hashes its own immutable compressed spool independently.
            stats = reader.stats
            if (stats.compressed_bytes != selection[source_path]["bytes"]
                    or stats.compressed_sha256 != "sha256:" + selection[source_path]["sha256"]):
                raise VerificationError("SOURCE_CHANGED_DURING_READ")
            summary = aggregate_reconstruction(reducer)
            summary["selected_series_id"] = series  # public source manifest identifier only
            summary["envelopes_n"] = reader.stats.envelopes_yielded
            summaries.append(summary)
        print(json.dumps({"status": "COMPLETE", "source_commit": commit,
                          "mode": "VIRTUAL_FILE_ORDER", "series": summaries},
                         sort_keys=True, separators=(",", ":")))
        return 0
    except VerificationError as error:
        code = error.code
    except Exception as error:
        # Dependency errors and reducer codes must not echo private source data.
        code = getattr(error, "code", "RECONSTRUCTION_UNAVAILABLE")
    print(json.dumps({"status": "FAILED", "error_code": str(code)}, sort_keys=True))
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
