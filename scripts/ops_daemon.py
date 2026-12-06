"""Stage 7 autonomous operations CLI daemon for idempotent intake, patch sync, and health checks.

Supports single-cycle (`--once`), continuous polling (`--poll-interval-seconds`), and read-only
health inspection (`--check-health`) without ever printing credentials, tokens, or raw host paths.
"""
from __future__ import annotations

import argparse
from datetime import UTC, datetime
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "contracts/python"))
sys.path.insert(0, str(ROOT / "backend"))

from rift_oracle.adapters.grid.series_state import LOOPFEED_SERIES_ID, OPEN_ACCESS_KEY_ENV
from rift_oracle.ops_runner import (
    GridSeriesStateIntakeAdapter,
    IntakeSourceAdapter,
    OpsRunner,
    RiotDataDragonIntakeAdapter,
    SyntheticIntakeAdapter,
)


def _build_adapters(mode: str, *, grid_series_id: str | None = None) -> list[IntakeSourceAdapter]:
    if mode == "synthetic":
        return [
            SyntheticIntakeAdapter(source_name="synthetic-grid-catalog"),
            RiotDataDragonIntakeAdapter(source_name="riot-data-dragon"),
        ]
    adapters: list[IntakeSourceAdapter] = [
        RiotDataDragonIntakeAdapter(source_name="riot-data-dragon"),
    ]
    series_id = grid_series_id or os.environ.get("RIFT_OPS_GRID_SERIES_ID", "").strip() or LOOPFEED_SERIES_ID
    adapters.append(
        GridSeriesStateIntakeAdapter(
            series_id=series_id,
            source_name="grid-series-state",
            api_key=os.environ.get(OPEN_ACCESS_KEY_ENV),
        )
    )
    return adapters


def _run_once(runner: OpsRunner, mode: str, *, grid_series_id: str | None = None) -> dict[str, object]:
    now = datetime.now(UTC)
    if mode == "synthetic":
        runner.patch_analyzer.seed_known_patch_pair()
    adapters = _build_adapters(mode, grid_series_id=grid_series_id)
    summary = runner.run_cycle(adapters, now_utc=now, sleep_fn=lambda _: None)
    return summary.model_dump(mode="json")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--state-dir",
        type=Path,
        default=ROOT / ".local" / "ops-state",
        help="Persistent directory for ops_state.sqlite (created with 0o700/0o600 permissions).",
    )
    parser.add_argument(
        "--mode",
        choices=["synthetic", "configured"],
        default="synthetic",
        help="synthetic = offline deterministic rehearsal; configured = Riot local catalog + GRID Series State env.",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Execute a single intake/patch cycle, print JSON summary, and exit.",
    )
    parser.add_argument(
        "--poll-interval-seconds",
        type=int,
        default=60,
        help="Interval between polling cycles in continuous daemon mode (minimum 5).",
    )
    parser.add_argument(
        "--check-health",
        action="store_true",
        help="Print read-only OpsHealthResponse JSON and exit (0 if HEALTHY/UNCONFIGURED, 1 if DEGRADED).",
    )
    parser.add_argument(
        "--grid-series-id",
        default=None,
        help="Optional numeric GRID series ID in configured mode (defaults to Loopfeed 3).",
    )
    args = parser.parse_args(argv)

    if args.poll_interval_seconds < 1:
        parser.error("--poll-interval-seconds must be >= 1")

    runner_mode = "SYNTHETIC" if args.mode == "synthetic" else "CONFIGURED"
    runner = OpsRunner(args.state_dir, mode=runner_mode)

    if args.check_health:
        health = runner.build_health_response()
        print(health.model_dump_json(indent=2))
        return 1 if health.status == "DEGRADED" else 0

    if args.once:
        payload = _run_once(runner, args.mode, grid_series_id=args.grid_series_id)
        print(json.dumps(payload, indent=2, sort_keys=True))
        return 0

    try:
        while True:
            payload = _run_once(runner, args.mode, grid_series_id=args.grid_series_id)
            print(json.dumps(payload, sort_keys=True), flush=True)
            time.sleep(args.poll_interval_seconds)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
