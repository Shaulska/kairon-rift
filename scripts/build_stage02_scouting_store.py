"""Build the deterministic Stage 2 precomputed SQLite scouting store outside Git.

Reads only the cached kr-grid-02-exp/extracted_corpus.json (zero re-streaming of
.jsonl.zst archives), excludes split == 'regression' series to align with
kr-grid-02-frozen/starter_prequential_state.json, verifies the pinned starter
commit, and writes an atomic 0o600 SQLite store plus a SHA-256 receipt outside
the repository.
"""
from __future__ import annotations

import argparse
import csv
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "contracts/python"))
sys.path.insert(0, str(ROOT / "backend"))

from rift_oracle.scouting import ScoutingService, populate_scouting_db

PINNED_STARTER_COMMIT = "af2355877299e99b27e247951415e6fb5a40fc82"
DEFAULT_STARTER = ROOT.parent / "stl-hackathon-2026-grid-starter"
DEFAULT_CORPUS = DEFAULT_STARTER / "kairon-stage01-v016/kr-grid-02-exp/extracted_corpus.json"
DEFAULT_TEAMS_CSV = DEFAULT_STARTER / "meta/teams.csv"
DEFAULT_OUTPUT = DEFAULT_STARTER / "kairon-stage01-v016/scouting_stage02.sqlite"


def load_team_names(teams_csv: Path | None) -> dict[str, str]:
    if teams_csv is None or not teams_csv.is_file():
        return {}
    names: dict[str, str] = {}
    with teams_csv.open("r", encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            if (row.get("title") or "").strip().lower() != "lol":
                continue
            tid = (row.get("team_id") or "").strip()
            name = (row.get("name") or "").strip()
            if tid and name:
                names[tid] = name
    return names


def build_scouting_store(
    corpus_path: Path,
    output_path: Path,
    *,
    teams_csv: Path | None = None,
    expected_commit: str | None = PINNED_STARTER_COMMIT,
) -> dict[str, Any]:
    os.umask(0o077)
    t0 = time.monotonic()
    raw = corpus_path.read_bytes()
    corpus_digest = sha256(raw).hexdigest()
    payload = json.loads(raw.decode("utf-8"))
    actual_commit = str(payload.get("source_commit") or "")
    if expected_commit is not None and actual_commit != expected_commit:
        raise ValueError(
            f"Corpus source_commit mismatch: expected {expected_commit}, got {actual_commit!r}"
        )

    team_names = load_team_names(teams_csv)
    output_path = output_path.resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)

    fd, tmp_name = tempfile.mkstemp(prefix=".scouting_stage02_", suffix=".sqlite.tmp", dir=str(output_path.parent))
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        os.chmod(tmp_path, 0o600)
        conn = sqlite3.connect(str(tmp_path))
        try:
            conn.execute("PRAGMA page_size = 4096")
            conn.execute("PRAGMA journal_mode = DELETE")
            conn.execute("PRAGMA synchronous = OFF")
            counts = populate_scouting_db(conn, payload, team_names=team_names, corpus_sha256=corpus_digest)
            conn.execute("ANALYZE")
            conn.commit()
        finally:
            conn.close()
        os.chmod(tmp_path, 0o600)
        os.replace(tmp_path, output_path)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink()
        raise

    db_bytes = output_path.read_bytes()
    db_sha256 = sha256(db_bytes).hexdigest()
    build_seconds = round(time.monotonic() - t0, 3)

    receipt = {
        "schema_version": "1.0",
        "source_commit": actual_commit,
        "corpus_file": corpus_path.name,
        "corpus_sha256": corpus_digest,
        "sqlite_file": output_path.name,
        "sqlite_bytes": len(db_bytes),
        "sqlite_sha256": db_sha256,
        "counts": counts,
    }
    receipt_path = output_path.with_name(output_path.name + ".sha256.json")
    receipt_fd, receipt_tmp = tempfile.mkstemp(prefix=".scouting_receipt_", suffix=".json.tmp", dir=str(output_path.parent))
    os.close(receipt_fd)
    receipt_tmp_path = Path(receipt_tmp)
    try:
        receipt_tmp_path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        os.chmod(receipt_tmp_path, 0o600)
        os.replace(receipt_tmp_path, receipt_path)
    except Exception:
        if receipt_tmp_path.exists():
            receipt_tmp_path.unlink()
        raise

    return {
        **receipt,
        "build_seconds": build_seconds,
        "output_path": str(output_path),
        "receipt_path": str(receipt_path),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS)
    parser.add_argument("--teams-csv", type=Path, default=DEFAULT_TEAMS_CSV)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--expected-commit", default=PINNED_STARTER_COMMIT)
    parser.add_argument("--smoke-team", default=None, help="Optional team_id for an aggregate read-only smoke query.")
    parser.add_argument("--smoke-as-of", default=None, help="Optional UTC timestamp for the smoke query.")
    args = parser.parse_args()

    result = build_scouting_store(
        args.corpus,
        args.output,
        teams_csv=args.teams_csv if args.teams_csv and args.teams_csv.is_file() else None,
        expected_commit=args.expected_commit or None,
    )
    summary: dict[str, Any] = {
        "status": "OK",
        "source_commit": result["source_commit"],
        "build_seconds": result["build_seconds"],
        "sqlite_bytes": result["sqlite_bytes"],
        "sqlite_sha256": result["sqlite_sha256"],
        "corpus_sha256": result["corpus_sha256"],
        "counts": result["counts"],
    }
    if args.smoke_team:
        service = ScoutingService(Path(result["output_path"]))
        teams_view = service.list_teams()
        as_of = args.smoke_as_of or teams_view["default_as_of"]
        profile = service.build_profile(args.smoke_team, as_of)
        summary["smoke"] = {
            "source_mode": profile["source_mode"],
            "as_of": profile["as_of"],
            "effective_release_cutoff": profile["effective_release_cutoff"],
            "eligible_series_count": profile["eligible_series_count"],
            "eligible_team_maps": profile["eligible_team_maps"],
            "matched_patches_count": len(profile["matched_patches"]),
            "role_resolved_picks": profile["role_pools"]["resolved_picks"],
            "role_unresolved_picks": profile["role_pools"]["unresolved_picks"],
            "blind_picks": profile["blind_picks"],
            "team_first_dragon": profile["objectives"]["team"]["first_dragon"],
            "team_void_grub": profile["objectives"]["team"]["void_grub"],
            "peer_team_maps": profile["objectives"]["matched_patch_peers"]["team_maps"],
            "peer_first_dragon": profile["objectives"]["matched_patch_peers"]["first_dragon"],
            "peer_void_grub": profile["objectives"]["matched_patch_peers"]["void_grub"],
            "spatial_team": profile["spatial"]["team"],
            "spatial_peers": profile["spatial"]["matched_patch_peers"],
            "sparse_support": profile["exclusions"]["sparse_support"],
            "episodes_returned": len(profile["episodes"]),
        }
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
