"""Write a bounded GRID source audit outside the application repository."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import tempfile

from rift_oracle.adapters.grid.audit import AuditError, AuditLimits, build_audit, validate_external_locations
from rift_oracle.adapters.grid.reader import ReaderLimits


def _write_report(output: Path, report: dict) -> None:
    """Replace the report path without following or truncating an old inode."""
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=output.parent,
                prefix=".rift-grid-audit-", suffix=".tmp", delete=False) as target:
            temporary = Path(target.name)
            json.dump(report, target, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False)
            target.write("\n")
            target.flush()
            os.fsync(target.fileno())
        os.replace(temporary, output)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", required=True, type=Path)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--series-id", action="append", required=True, dest="series_ids")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--max-envelopes", type=int, default=None, help="Optional per-file prefix limit; a limited run is explicitly incomplete.")
    parser.add_argument("--max-expanded-mib", type=int, default=512)
    args = parser.parse_args(argv)
    root = Path(__file__).resolve().parents[1]
    try:
        source, output = validate_external_locations(args.source_dir, args.output, root)
        limits = AuditLimits(max_envelopes=args.max_envelopes)
        readers = ReaderLimits(max_expanded_bytes=args.max_expanded_mib * 1024 * 1024)
        report = build_audit(source, args.source_commit, args.series_ids, limits, readers)
        _write_report(output, report)
    except (AuditError, ValueError, OSError) as error:
        code = error.code if isinstance(error, AuditError) else "IO_ERROR" if isinstance(error, OSError) else "INVALID_ARGUMENT"
        print(json.dumps({"status": "FAILED", "code": code}))
        return 2
    print(json.dumps({"status": report["status"], "selected_files_n": len(report["selected_files"]),
        "profiled_envelopes_n": report["totals"]["profiled_envelopes_n"],
        "profiled_event_objects_n": report["totals"]["profiled_event_objects_n"],
        "audit_content_hash": report["audit_content_hash"]}))
    return 0 if report["status"] == "COMPLETE_SELECTED_SCOPE" else 2


if __name__ == "__main__":
    raise SystemExit(main())
