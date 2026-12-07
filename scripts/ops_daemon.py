"""Stage 7 autonomous operations CLI daemon for idempotent intake, patch sync, and health checks.

Supports single-cycle (`--once`), continuous polling (`--poll-interval-seconds`), and read-only
health inspection (`--check-health`) without ever printing credentials, tokens, or raw host paths.
"""
from __future__ import annotations

import argparse
from datetime import UTC, datetime
import fcntl
import json
import os
from pathlib import Path
import signal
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


def _acquire_daemon_lock(state_dir: Path):
    """Acquire a non-blocking exclusive lockfile so only one daemon writes to state_dir."""
    state_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(state_dir, 0o700)
    lock_path = state_dir / ".ops_daemon.lock"
    fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
    os.chmod(lock_path, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(fd)
        return None
    lock_file = os.fdopen(fd, "w+", encoding="utf-8")
    lock_file.seek(0)
    lock_file.truncate()
    lock_file.write(f"{os.getpid()}\n")
    lock_file.flush()
    return lock_file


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


def _run_once(
    runner: OpsRunner,
    mode: str,
    *,
    grid_series_id: str | None = None,
    auth_blocked_sources: set[str] | None = None,
) -> dict[str, object]:
    now = datetime.now(UTC)
    if mode == "synthetic":
        runner.patch_analyzer.seed_known_patch_pair()
    adapters = _build_adapters(mode, grid_series_id=grid_series_id)
    if auth_blocked_sources:
        adapters = [a for a in adapters if a.source_name not in auth_blocked_sources]
    sleep_fn = (lambda _: None) if mode == "synthetic" else None
    summary = runner.run_cycle(adapters, now_utc=now, sleep_fn=sleep_fn)
    stale_alerts = runner.check_stale_state(now_utc=now)
    if auth_blocked_sources is not None:
        for alert in summary.alerts_emitted:
            if alert.code == "AUTH_EXPIRED_401":
                auth_blocked_sources.add(alert.source_name)
    payload = summary.model_dump(mode="json")
    if stale_alerts:
        payload["stale_alerts_emitted"] = [a.model_dump(mode="json") for a in stale_alerts]
    return payload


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
        help="Interval between polling cycles in continuous daemon mode (minimum 1).",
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

    if args.check_health:
        runner = OpsRunner(args.state_dir, mode=runner_mode, read_only=True)
        health = runner.build_health_response()
        print(health.model_dump_json(indent=2))
        return 1 if health.status == "DEGRADED" else 0

    lock_handle = _acquire_daemon_lock(args.state_dir.resolve())
    if lock_handle is None:
        print(
            json.dumps({"error": "DAEMON_ALREADY_RUNNING", "message": "Another ops_daemon instance holds the state-dir lock."}),
            file=sys.stderr,
        )
        return 1

    stop_requested = False

    def _handle_stop(_signum: int, _frame: object) -> None:
        nonlocal stop_requested
        stop_requested = True

    prev_sigterm = signal.signal(signal.SIGTERM, _handle_stop)
    prev_sigint = signal.signal(signal.SIGINT, _handle_stop)

    try:
        runner = OpsRunner(args.state_dir, mode=runner_mode)

        if args.once:
            payload = _run_once(runner, args.mode, grid_series_id=args.grid_series_id)
            print(json.dumps(payload, indent=2, sort_keys=True))
            return 0

        auth_blocked_sources: set[str] = set()
        while not stop_requested:
            try:
                payload = _run_once(
                    runner,
                    args.mode,
                    grid_series_id=args.grid_series_id,
                    auth_blocked_sources=auth_blocked_sources,
                )
                print(json.dumps(payload, sort_keys=True), flush=True)
            except Exception as exc:  # noqa: BLE001 - keep daemon alive across transient cycle errors
                print(
                    json.dumps(
                        {
                            "error": "OPS_CYCLE_TRANSIENT_FAILURE",
                            "error_type": type(exc).__name__,
                            "timestamp_utc": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
                        },
                        sort_keys=True,
                    ),
                    file=sys.stderr,
                    flush=True,
                )
            deadline = time.monotonic() + args.poll_interval_seconds
            while not stop_requested and time.monotonic() < deadline:
                time.sleep(min(0.5, max(0.0, deadline - time.monotonic())))
        return 0
    finally:
        signal.signal(signal.SIGTERM, prev_sigterm)
        signal.signal(signal.SIGINT, prev_sigint)
        try:
            fcntl.flock(lock_handle.fileno(), fcntl.LOCK_UN)
        finally:
            lock_handle.close()


if __name__ == "__main__":
    raise SystemExit(main())
