"""Acquire and verify the pinned GRID audit sample outside the project."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from rift_oracle.adapters.grid.acquire import AcquisitionError, acquire_sample


def main(argv: list[str] | None = None) -> int:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--destination", type=Path, default=root.parent / "stl-hackathon-2026-grid-starter")
    parser.add_argument("--manifest", type=Path, default=root / "data_sources" / "grid_starter_sample_v1.json")
    args = parser.parse_args(argv)
    try:
        result = acquire_sample(args.destination, args.manifest, project_root=root)
    except AcquisitionError as error:
        print(json.dumps({"status": "FAILED", "code": error.code}))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
