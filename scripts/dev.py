"""Run the synthetic coaching application on loopback with persistent PostgreSQL."""

from __future__ import annotations

import argparse
from contextlib import ExitStack
import os
from pathlib import Path
import sqlite3
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.local_postgres import LocalPostgres


def _scouting_store_status(path: Path) -> tuple[str | None, bool]:
    if not path.is_file() or path.is_symlink():
        return None, False
    try:
        with sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=1) as conn:
            meta = dict(conn.execute("SELECT key, value FROM meta WHERE key IN ('source_mode', 'source_commit', 'schema_version')"))
            tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if not {"team_maps", "role_picks", "draft_actions"}.issubset(tables):
                return meta.get("source_mode"), False
            receipt_columns = []
            for table in ("team_maps", "role_picks", "draft_actions"):
                columns = {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
                receipt_columns.append("source_received_at" in columns)
    except sqlite3.Error:
        return None, False
    source_mode = meta.get("source_mode")
    receipt_schema = all(receipt_columns)
    if receipt_schema:
        from rift_oracle.scouting import SCOUTING_STORE_VERSION
        if meta.get("schema_version") != SCOUTING_STORE_VERSION:
            return source_mode, False
    if any(receipt_columns) and not receipt_schema:
        return source_mode, False
    if source_mode == "LEAGUEPEDIA_ARCHIVE":
        return source_mode, receipt_schema
    return source_mode, source_mode in {None, "LOCAL_GRID_ARCHIVE"}


def discover_local_data(data_dir: Path, grid_starter: Path | None = None) -> dict[str, Path]:
    """Find optional external stores without changing the clean-clone fixture defaults."""
    resolved_data_dir = data_dir.resolve()
    if resolved_data_dir == ROOT or resolved_data_dir.is_relative_to(ROOT):
        raise ValueError("--local-data must point outside the Git repository.")
    starter = (grid_starter or ROOT.parent / "stl-hackathon-2026-grid-starter").resolve()
    if starter == ROOT or starter.is_relative_to(ROOT):
        raise ValueError("--grid-starter must point outside the Git repository.")
    discovered: dict[str, Path] = {}

    def first_file(key: str, candidates: tuple[Path, ...]) -> None:
        for candidate in candidates:
            if candidate.is_file() and not candidate.is_symlink():
                discovered[key] = candidate.resolve()
                return

    first_file("kb_db", (data_dir / "tier1_kb.sqlite",))
    first_file("catalog_path", (data_dir / "riot" / "catalog.sqlite3",))
    scouting_candidates = (
        starter / "kairon-stage01-v016" / "scouting_stage02.sqlite",
        data_dir / "scouting_stage02.sqlite",
    )
    for candidate in scouting_candidates:
        if not candidate.is_file() or candidate.is_symlink():
            continue
        source_mode, compatible = _scouting_store_status(candidate)
        if compatible:
            discovered["scouting_db"] = candidate.resolve()
            break
        if source_mode == "LEAGUEPEDIA_ARCHIVE":
            discovered["rebuild_scouting_db"] = candidate.resolve()
    for candidate in (
        data_dir / "kr-grid-02-frozen",
        starter / "kairon-stage01-v016" / "kr-grid-02-frozen",
        starter / "kr-grid-02-frozen",
    ):
        if (candidate / "frozen_manifest.json").is_file():
            discovered["m02_frozen_dir"] = candidate.resolve()
            break
    if starter.is_dir():
        discovered["source_root"] = starter.resolve()
    if (data_dir / "ops").is_dir():
        discovered["ops_state_dir"] = (data_dir / "ops").resolve()
    return discovered


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--data-dir", type=Path, default=ROOT / ".local/postgres")
    parser.add_argument("--local-data", type=Path, default=None, help="Opt in to discover private external data stores; omitted on a clean-clone fixture start.")
    parser.add_argument("--grid-starter", type=Path, default=None, help="Optional local GRID starter root for --local-data discovery.")
    parser.add_argument("--riot-catalog", type=Path, default=None, help="Optional external Data Dragon SQLite cache.")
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
    from rift_oracle.adapters.riot_catalog import DEFAULT_CACHE
    from rift_oracle.adapters.grid.series_state import OPEN_ACCESS_KEY_ENV, SeriesStateObserver
    from rift_oracle.app import create_app
    from rift_oracle.auth import SHARED_AUTH_ENV, StaffAuthenticator
    from rift_oracle.stage01_episode import load_episode
    from rift_oracle.stage01_model import Stage01Scorer

    discovered = discover_local_data(args.local_data, args.grid_starter) if args.local_data else {}

    def configured_path(cli_value: Path | None, env_name: str, discovery_key: str) -> Path | None:
        if cli_value is not None:
            return cli_value
        env_value = os.environ.get(env_name, "").strip()
        if env_value:
            return Path(env_value)
        return discovered.get(discovery_key)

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

    scouting_db_path = configured_path(args.scouting_db, "RIFT_SCOUTING_DB_PATH", "scouting_db")
    if scouting_db_path is not None and not scouting_db_path.is_file():
        parser.error(f"--scouting-db file not found: {scouting_db_path}")

    m02_frozen_dir = configured_path(args.m02_frozen_dir, "RIFT_M02_FROZEN_DIR", "m02_frozen_dir")
    if m02_frozen_dir is not None and not (m02_frozen_dir / "frozen_manifest.json").is_file():
        parser.error(f"--m02-frozen-dir manifest not found: {m02_frozen_dir / 'frozen_manifest.json'}")

    monitor_source_root = configured_path(args.source_root, "RIFT_MONITOR_SOURCE_ROOT", "source_root")
    if monitor_source_root is not None and not monitor_source_root.is_dir():
        parser.error(f"--source-root directory not found: {monitor_source_root}")

    ops_state_dir = configured_path(args.ops_state_dir, "RIFT_OPS_STATE_DIR", "ops_state_dir")
    catalog_path = configured_path(args.riot_catalog, "RIFT_RIOT_CATALOG_PATH", "catalog_path")
    connected = {
        "Tier-1 KB": configured_path(args.kb_db, "RIFT_KB_DB_PATH", "kb_db"),
        "Scouting": scouting_db_path,
        "M02": m02_frozen_dir,
        "Data Dragon": catalog_path,
        "GRID source": monitor_source_root,
    }
    active = [name for name, path in connected.items() if path is not None]
    if active:
        print("Local inputs detected: " + ", ".join(active) + ". Check admission in Lab > Observer & Replay Tools.", flush=True)
    if discovered.get("rebuild_scouting_db"):
        print("Leaguepedia scouting archive needs refresh; run scripts/sync_all_data.py --once before using real-draft scouting.", flush=True)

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
                kb_db_path=configured_path(args.kb_db, "RIFT_KB_DB_PATH", "kb_db"),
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
        app = create_app(database_url, catalog_path=catalog_path or DEFAULT_CACHE,
                         scenario=scenario, unavailable_reason=reason, delayed_series=delayed_series,
                         replay_observer=ReplayObserver(historical), stage01_scorer=scorer,
                         kb_db_path=configured_path(args.kb_db, "RIFT_KB_DB_PATH", "kb_db"),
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
