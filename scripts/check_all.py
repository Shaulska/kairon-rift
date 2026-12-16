"""Run the reproducible first-slice checks without starting a shared service."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def check_synthetic_fixture_parity() -> int:
    """Verify fixtures/synthetic/*.{json,jsonl} and backend/rift_oracle/synthetic_fixtures/*.{json,jsonl} are byte-identical."""
    src_dir = ROOT / "fixtures/synthetic"
    pkg_dir = ROOT / "backend/rift_oracle/synthetic_fixtures"
    src_files = {
        p.name: p for p in src_dir.iterdir()
        if p.is_file() and p.suffix in (".json", ".jsonl")
    }
    pkg_files = {
        p.name: p for p in pkg_dir.iterdir()
        if p.is_file() and p.suffix in (".json", ".jsonl")
    }
    missing = sorted(set(src_files) - set(pkg_files))
    extra = sorted(set(pkg_files) - set(src_files))
    drifted = sorted(
        name for name in set(src_files) & set(pkg_files)
        if src_files[name].read_bytes() != pkg_files[name].read_bytes()
    )
    if missing or extra or drifted:
        print(
            json.dumps(
                {
                    "error": "SYNTHETIC_FIXTURE_PARITY_DRIFT",
                    "missing_in_package": missing,
                    "extra_in_package": extra,
                    "byte_mismatch": drifted,
                },
                indent=2,
            ),
            file=sys.stderr,
        )
        return 1
    print(f"Verified {len(src_files)} synthetic fixture files are byte-identical")
    return 0


def main() -> int:
    npm = shutil.which("npm")
    if npm is None:
        raise SystemExit("Node.js/npm are required. See README.md for the pinned runtime.")
    checks = [
        ("synthetic fixture parity", None),
        ("generated JSON schemas", [sys.executable, "scripts/generate_contracts.py", "--check"]),
        ("generated TypeScript", [npm, "run", "check", "--prefix", "contracts"]),
        ("contracts and PostgreSQL workflow", [sys.executable, "-m", "pytest", "-q"]),
        ("client types and production build", [npm, "run", "build", "--prefix", "frontend"]),
        ("documentation", [sys.executable, "scripts/check_docs.py"]),
        ("working-tree whitespace", ["git", "diff", "--check"]),
        ("staged whitespace", ["git", "diff", "--cached", "--check"]),
    ]
    results = []
    for label, command in checks:
        print(f"Checking {label}", flush=True)
        returncode = check_synthetic_fixture_parity() if command is None else subprocess.run(command, cwd=ROOT).returncode
        results.append({"check": label, "status": "PASS" if returncode == 0 else "FAIL"})
        if returncode:
            print(json.dumps({"status": "FAIL", "checks": results}, indent=2))
            return returncode
    print(json.dumps({"status": "PASS", "checks": results}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
