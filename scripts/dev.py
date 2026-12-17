"""Run the synthetic coaching application on loopback with persistent PostgreSQL."""

from __future__ import annotations

import argparse
from contextlib import ExitStack
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.local_postgres import LocalPostgres


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--data-dir", type=Path, default=ROOT / ".local/postgres")
    parser.add_argument("--build", action="store_true", help="Build the installed frontend dependencies before starting.")
    parser.add_argument("--api-only", action="store_true", help="Run only the API, for use with the Vite development server.")
    parser.add_argument("--source-coaching", action="store_true", help="Authenticate the local GRID sample and enable retrospective coaching.")
    stage = parser.add_mutually_exclusive_group()
    stage.add_argument("--stage01-window", action="store_true", help="Review the registered Stage 1 post-cutoff absence witness.")
    stage.add_argument("--stage01", action="store_true", help="Enable the registered Stage 1 objective episode and local M01 context.")
    parser.add_argument("--grid-series-id", help="Enable read-only GRID Series State for one approved series. Use 3 for LoL Loopfeed.")
    parser.add_argument("--kb-db", type=Path, help="External Tier-1 KB store (or set RIFT_KB_DB_PATH).")
    parser.add_argument("--scouting-db", type=Path, default=None, help="Optional path to a precomputed local Stage 2 scouting SQLite store (defaults to SYNTHETIC_FIXTURE).")
    parser.add_argument("--m02-frozen-dir", type=Path, default=None, help="Optional path to frozen M02_L2_cond weights directory containing frozen_manifest.json (defaults to SYNTHETIC_FIXTURE).")
    parser.add_argument("--source-root", type=Path, default=None, help="Optional path to a pinned local GRID starter archive directory for Stage 5 plan monitoring (defaults to SYNTHETIC_FIXTURE).")
    parser.add_argument("--ops-state-dir", type=Path, default=None, help="Optional directory containing Stage 7 ops_state.sqlite for /v1/ops/health (or set RIFT_OPS_STATE_DIR).")
    parser.add_argument("--shared-auth-config", type=Path, default=None, help="Optional path to JSON config enabling opt-in SHARED_STAFF authentication and team isolation.")
    parser.add_argument(
        "--mode",
        choices=("local", "hosted"),
        default=os.environ.get("RIFT_MODE", "local").strip().lower() or "local",
        help="Runtime mode: local (default LOCAL_LOOPBACK) or hosted (opt-in multi-tenant HOSTED_TEAM).",
    )
    parser.add_argument("--host", default="127.0.0.1", help="Bind address (defaults to 127.0.0.1; non-loopback requires --shared-auth-config, RIFT_SHARED_AUTH_JSON, or --mode hosted).")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    if args.build:
        npm = shutil.which("npm")
        if npm is None:
            parser.error("Node.js/npm are required to build the web client.")
        subprocess.run([npm, "run", "build", "--prefix", str(ROOT / "frontend")], cwd=ROOT, check=True)

    distribution = ROOT / "frontend/dist"
    if not args.api_only and not (distribution / "index.html").is_file():
        parser.error("Build the client first: npm ci --prefix frontend, then npm run build --prefix frontend.")

    import uvicorn
    from fastapi.staticfiles import StaticFiles
    from rift_oracle.adapters.grid.series_state import OPEN_ACCESS_KEY_ENV, SeriesStateObserver
    from rift_oracle.app import create_app
    from rift_oracle.auth import SHARED_AUTH_ENV, StaffAuthenticator
    from rift_oracle.stage01_episode import load_episode
    from rift_oracle.stage01_model import Stage01Scorer

    staff_auth = None
    if args.shared_auth_config is not None:
        try:
            staff_auth = StaffAuthenticator.from_file(args.shared_auth_config)
        except ValueError as exc:
            parser.error(f"--shared-auth-config invalid: {exc}")
    elif os.environ.get(SHARED_AUTH_ENV, "").strip():
        try:
            staff_auth = StaffAuthenticator.from_json(os.environ[SHARED_AUTH_ENV])
        except ValueError as exc:
            parser.error(f"{SHARED_AUTH_ENV} invalid: {exc}")

    if args.mode == "hosted" and staff_auth is not None:
        parser.error("--mode hosted cannot be combined with --shared-auth-config or RIFT_SHARED_AUTH_JSON.")

    if args.mode != "hosted" and staff_auth is None and args.host not in ("127.0.0.1", "localhost", "::1"):
        parser.error("Non-loopback --host requires --shared-auth-config, RIFT_SHARED_AUTH_JSON, or --mode hosted.")

    delayed_series = None
    if args.grid_series_id is not None:
        try:
            delayed_series = SeriesStateObserver.open_access(args.grid_series_id, os.environ.get(OPEN_ACCESS_KEY_ENV))
        except ValueError as exc:
            parser.error(str(exc))

    scouting_db_path = args.scouting_db
    if scouting_db_path is None:
        env_scouting_db = os.environ.get("RIFT_SCOUTING_DB_PATH")
        if env_scouting_db:
            scouting_db_path = Path(env_scouting_db)
    if scouting_db_path is not None and not scouting_db_path.is_file():
        parser.error(f"--scouting-db file not found: {scouting_db_path}")

    m02_frozen_dir = args.m02_frozen_dir
    if m02_frozen_dir is None:
        env_m02_dir = os.environ.get("RIFT_M02_FROZEN_DIR")
        if env_m02_dir:
            m02_frozen_dir = Path(env_m02_dir)
    if m02_frozen_dir is not None and not (m02_frozen_dir / "frozen_manifest.json").is_file():
        parser.error(f"--m02-frozen-dir manifest not found: {m02_frozen_dir / 'frozen_manifest.json'}")

    monitor_source_root = args.source_root
    if monitor_source_root is None:
        env_source_root = os.environ.get("RIFT_MONITOR_SOURCE_ROOT")
        if env_source_root:
            monitor_source_root = Path(env_source_root)
    if monitor_source_root is not None and not monitor_source_root.is_dir():
        parser.error(f"--source-root directory not found: {monitor_source_root}")

    ops_state_dir = args.ops_state_dir
    if ops_state_dir is None:
        env_ops_dir = os.environ.get("RIFT_OPS_STATE_DIR", "").strip()
        if env_ops_dir:
            ops_state_dir = Path(env_ops_dir)

    with ExitStack() as stack:
        database_url = os.environ.get("RIFT_DATABASE_URL")
        from rift_oracle.timed_replay import ReplayObserver
        historical = None
        scenario = None
        scorer = None
        reason = "Start with --source-coaching to load the verified local scenario."
        if args.source_coaching:
            if database_url:
                parser.error("--source-coaching requires the managed local database")
            from scripts.check_grid_coaching import AdmissionError, build_scenario, historical_replay, load_inputs
            try:
                inputs = load_inputs()
                scenario = build_scenario(inputs)
                historical = historical_replay(inputs, scenario.frames)
            except Exception as exc:
                code = str(exc) if isinstance(exc, AdmissionError) else getattr(exc, "code", "SOURCE_UNAVAILABLE")
                reason = f"Local scenario admission failed ({code})."
                print(reason, flush=True)
        if args.stage01 or args.stage01_window:
            if database_url:
                parser.error("--stage01 requires the managed local database")
            source = ROOT.parent / "stl-hackathon-2026-grid-starter"
            historical = load_episode(source, window=args.stage01_window)
            scorer = Stage01Scorer(source / "kairon-stage01-v016/kr-grid-01-v1/m01-integration.json")
        if args.mode == "hosted":
            from rift_oracle.hosted import create_hosted_app
            from rift_oracle.hosted_store import HostedSettings
            try:
                hosted_cfg = HostedSettings.from_env()
            except (RuntimeError, ValueError) as exc:
                parser.error(f"Hosted mode configuration invalid: {exc}")
            app = create_hosted_app(
                hosted_cfg,
                serve_static_dir=None if args.api_only else distribution,
                scenario=scenario,
                unavailable_reason=reason,
                delayed_series=delayed_series,
                replay_observer=ReplayObserver(historical),
                stage01_scorer=scorer,
                kb_db_path=args.kb_db,
                scouting_db_path=scouting_db_path,
                m02_frozen_dir=m02_frozen_dir,
                monitor_source_root=monitor_source_root,
                ops_state_dir=ops_state_dir,
            )
            print(f"Kairon Rift hosted mode ({hosted_cfg.environment}): origin {hosted_cfg.origin} on {args.host}:{args.port}", flush=True)
            print("Multi-tenant HOSTED_TEAM mode active. Run offline migrate and provision-team before serving traffic.", flush=True)
            uvicorn.run(app, host=args.host, port=args.port, log_level="info")
            return
        if not database_url:
            database = stack.enter_context(LocalPostgres(args.data_dir))
            database_url = database.get_uri()
        app = create_app(database_url, scenario=scenario, unavailable_reason=reason, delayed_series=delayed_series,
                         replay_observer=ReplayObserver(historical), stage01_scorer=scorer,
                         kb_db_path=args.kb_db,
                         scouting_db_path=scouting_db_path, m02_frozen_dir=m02_frozen_dir,
                         monitor_source_root=monitor_source_root,
                         ops_state_dir=ops_state_dir,
                         staff_auth=staff_auth)
        if not args.api_only:
            app.mount("/", StaticFiles(directory=distribution, html=True), name="coach-client")
        print(f"Kairon Rift synthetic workspace: http://{args.host}:{args.port}", flush=True)
        if app.state.staff_auth.mode == "ACCOUNTS_OIDC_EMAIL":
            print("Account mode enabled. Sign in to open personal or team preparation.", flush=True)
        elif staff_auth is not None:
            print("Shared staff mode enabled. Staff authentication, role permissions, and team isolation are active.", flush=True)
        else:
            print("Local single-user mode. PostgreSQL data persists when the server stops.", flush=True)
        uvicorn.run(app, host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
