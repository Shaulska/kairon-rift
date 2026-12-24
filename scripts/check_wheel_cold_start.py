#!/usr/bin/env python3
# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""Verify that the built wheel packages all runtime assets and imports cleanly outside the repo."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]

REQUIRED_WHEEL_ENTRIES = (
    "rift_oracle/__init__.py",
    "rift_oracle/app.py",
    "rift_oracle/demo_guards.py",
    "rift_oracle/fixture.py",
    "rift_oracle/hosted.py",
    "rift_oracle/hosted_store.py",
    "rift_oracle/hosted.sql",
    "rift_oracle/adapters/__init__.py",
    "rift_oracle/adapters/grid/__init__.py",
    "rift_oracle/adapters/kb/__init__.py",
    "rift_oracle/synthetic_fixtures/__init__.py",
    "rift_oracle/synthetic_fixtures/manifest.json",
    "rift_oracle/synthetic_fixtures/two_map_v1.json",
    "rift_oracle/synthetic_fixtures/series_rehearsals_v1.json",
    "rift_oracle/synthetic_fixtures/first_selection_v1.json",
    "rift_oracle/synthetic_fixtures/plan_assessment_v1.json",
    "rift_oracle/synthetic_fixtures/draft_cohort_v1.json",
    "rift_oracle/synthetic_fixtures/later_map_cohorts_v1.json",
    "rift_oracle/synthetic_fixtures/timed_replay.jsonl",
    "rift_contracts/__init__.py",
    "rift_contracts/models.py",
)

_COLD_START_PROBE = """
import importlib.resources as resources
import json
from pathlib import Path
import sys

repo_root = Path(sys.argv[1]).resolve()
extracted = Path(sys.argv[2]).resolve()

# Remove repository source roots (and editable meta-path hooks) while keeping the Python stdlib and site-packages.
blocked_roots = (
    repo_root,
    (repo_root / "backend").resolve(),
    (repo_root / "contracts").resolve(),
    (repo_root / "contracts" / "python").resolve(),
)
cleaned = []
for entry in sys.path:
    if not entry:
        continue
    try:
        resolved = Path(entry).resolve()
    except OSError:
        cleaned.append(entry)
        continue
    if resolved in blocked_roots or any(
        resolved.is_relative_to(src_dir) for src_dir in blocked_roots[1:]
    ):
        continue
    cleaned.append(entry)
sys.meta_path[:] = [
    finder for finder in sys.meta_path
    if "editable" not in type(finder).__name__.lower()
]
sys.path[:] = [str(extracted), *cleaned]

import rift_contracts
import rift_oracle
import rift_oracle.app
import rift_oracle.demo_guards
import rift_oracle.fixture
import rift_oracle.hosted
import rift_oracle.hosted_store

modules = (
    rift_contracts,
    rift_oracle,
    rift_oracle.app,
    rift_oracle.demo_guards,
    rift_oracle.fixture,
    rift_oracle.hosted,
    rift_oracle.hosted_store,
)
origins = {}
for mod in modules:
    origin = Path(mod.__file__).resolve()
    if not origin.is_relative_to(extracted):
        raise AssertionError(f"Module {mod.__name__} resolved outside extracted wheel: {origin}")
    if origin.is_relative_to(repo_root):
        raise AssertionError(f"Module {mod.__name__} resolved inside repo checkout: {origin}")
    origins[mod.__name__] = str(origin.relative_to(extracted))

fixture = rift_oracle.fixture.FIXTURE
assert fixture["fixture_id"] == "connected-two-map-v1", fixture.get("fixture_id")
assert len(rift_oracle.fixture.SERIES_CHAMPIONS) >= 20
assert rift_oracle.fixture.FIXTURE_PATH.resolve().is_relative_to(extracted)

hosted_sql_file = Path(rift_oracle.hosted_store.__file__).with_name("hosted.sql").resolve()
assert hosted_sql_file.is_file(), f"Missing hosted.sql next to hosted_store: {hosted_sql_file}"
assert hosted_sql_file.is_relative_to(extracted)
hosted_sql_text = hosted_sql_file.read_text(encoding="utf-8")
assert "CREATE SCHEMA IF NOT EXISTS hosted" in hosted_sql_text
hosted_sql_res = resources.files("rift_oracle").joinpath("hosted.sql").read_text(encoding="utf-8")
assert hosted_sql_res == hosted_sql_text

fixture_pkg = resources.files("rift_oracle.synthetic_fixtures")
packaged_fixtures = sorted(
    p.name for p in fixture_pkg.iterdir()
    if p.is_file() and (p.name.endswith(".json") or p.name.endswith(".jsonl"))
)
assert len(packaged_fixtures) == 8, packaged_fixtures

cfg = rift_oracle.demo_guards.DemoGuardConfig.from_env({})
assert cfg.demo_auth_enabled is False
assert cfg.rate_limit_enabled is False
assert cfg.read_only_demo is False

print(json.dumps({
    "cwd": str(Path.cwd().resolve()),
    "fixture_id": fixture["fixture_id"],
    "packaged_fixtures": packaged_fixtures,
    "hosted_sql_bytes": len(hosted_sql_text.encode("utf-8")),
    "demo_defaults": {
        "demo_auth_enabled": cfg.demo_auth_enabled,
        "rate_limit_enabled": cfg.rate_limit_enabled,
        "read_only_demo": cfg.read_only_demo,
    },
    "module_origins": origins,
}, indent=2))
"""


def _stage_build_source(stage_dir: Path) -> None:
    for filename in ("pyproject.toml", "LICENSE", "NOTICE"):
        shutil.copy2(ROOT / filename, stage_dir / filename)
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo", ".DS_Store")
    shutil.copytree(ROOT / "backend" / "rift_oracle", stage_dir / "backend" / "rift_oracle", ignore=ignore)
    shutil.copytree(
        ROOT / "contracts" / "python" / "rift_contracts",
        stage_dir / "contracts" / "python" / "rift_contracts",
        ignore=ignore,
    )


def _find_uv() -> str | None:
    candidates = [
        shutil.which("uv"),
        str(ROOT / ".local" / "bootstrap" / "bin" / "uv"),
        "/opt/homebrew/bin/uv",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return candidate
    return None


def _build_wheel(stage_dir: Path, wheel_dir: Path) -> Path:
    env = dict(os.environ)
    local_uv_cache = ROOT / ".local" / "uv-cache"
    if local_uv_cache.is_dir() and not env.get("UV_CACHE_DIR"):
        env["UV_CACHE_DIR"] = str(local_uv_cache)
    local_uv_python = ROOT / ".local" / "uv-python"
    if local_uv_python.is_dir() and not env.get("UV_PYTHON_INSTALL_DIR"):
        env["UV_PYTHON_INSTALL_DIR"] = str(local_uv_python)

    uv_bin = _find_uv()
    attempts: list[list[str]] = []
    if uv_bin:
        attempts.append([uv_bin, "build", "--wheel", "--offline", "--out-dir", str(wheel_dir), str(stage_dir)])
        attempts.append([uv_bin, "build", "--wheel", "--out-dir", str(wheel_dir), str(stage_dir)])
    attempts.append([
        sys.executable, "-m", "pip", "wheel", "--no-deps", "--no-build-isolation",
        "--wheel-dir", str(wheel_dir), str(stage_dir),
    ])

    errors: list[str] = []
    for cmd in attempts:
        proc = subprocess.run(cmd, cwd=stage_dir, env=env, capture_output=True, text=True)
        if proc.returncode == 0:
            wheels = sorted(wheel_dir.glob("rift_oracle-*.whl"))
            if len(wheels) == 1:
                return wheels[0]
            errors.append(f"{cmd[0]} produced unexpected wheel count: {wheels}")
            continue
        errors.append(f"{' '.join(cmd)} exited {proc.returncode}: {(proc.stderr or proc.stdout).strip()[:400]}")
    raise RuntimeError("Failed to build wheel:\n" + "\n".join(errors))


def _safe_extract_wheel(wheel_path: Path, dest_dir: Path) -> list[str]:
    dest_resolved = dest_dir.resolve()
    with zipfile.ZipFile(wheel_path, "r") as archive:
        names = archive.namelist()
        for member in names:
            target = (dest_dir / member).resolve()
            if not target.is_relative_to(dest_resolved):
                raise RuntimeError(f"Unsafe wheel path traversal entry: {member}")
        archive.extractall(dest_dir)
    return names


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="kairon-wheel-cold-start-") as tmp_str:
        tmp = Path(tmp_str).resolve()
        stage_dir = tmp / "src"
        wheel_dir = tmp / "dist"
        extracted_dir = tmp / "extracted"
        workdir = tmp / "outside-workdir"
        for directory in (stage_dir, wheel_dir, extracted_dir, workdir):
            directory.mkdir(parents=True, exist_ok=True)

        _stage_build_source(stage_dir)
        wheel_path = _build_wheel(stage_dir, wheel_dir)
        entries = set(_safe_extract_wheel(wheel_path, extracted_dir))

        missing = [item for item in REQUIRED_WHEEL_ENTRIES if item not in entries]
        license_files = sorted(name for name in entries if name.endswith("/licenses/LICENSE") or name.endswith("/licenses/NOTICE"))
        if missing:
            print(json.dumps({"status": "FAIL", "missing_entries": missing}, indent=2), file=sys.stderr)
            return 1
        if len(license_files) < 2:
            print(json.dumps({"status": "FAIL", "missing_license_metadata": license_files}, indent=2), file=sys.stderr)
            return 1

        probe_env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
        proc = subprocess.run(
            [sys.executable, "-c", _COLD_START_PROBE, str(ROOT), str(extracted_dir)],
            cwd=workdir,
            env=probe_env,
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            print(proc.stdout, file=sys.stderr)
            print(proc.stderr, file=sys.stderr)
            return proc.returncode

        probe_result = json.loads(proc.stdout)
        print(json.dumps({
            "status": "PASS",
            "wheel": wheel_path.name,
            "wheel_entries": len(entries),
            "required_entries_verified": len(REQUIRED_WHEEL_ENTRIES),
            "license_metadata": license_files,
            "cold_start": probe_result,
        }, indent=2))
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
