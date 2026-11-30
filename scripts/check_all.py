"""Run the reproducible first-slice checks without starting a shared service."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    npm = shutil.which("npm")
    if npm is None:
        raise SystemExit("Node.js/npm are required. See README.md for the pinned runtime.")
    checks = [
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
        result = subprocess.run(command, cwd=ROOT)
        results.append({"check": label, "status": "PASS" if result.returncode == 0 else "FAIL"})
        if result.returncode:
            print(json.dumps({"status": "FAIL", "checks": results}, indent=2))
            return result.returncode
    print(json.dumps({"status": "PASS", "checks": results}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
