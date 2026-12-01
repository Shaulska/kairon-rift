#!/usr/bin/env python3
"""Check the English documentation baseline without third-party dependencies.

This is a documentation check. It does not validate the coaching application,
domain algorithms, source data, model quality, or permissions to use a dataset.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
SKIP_PARTS = {".git", ".local", ".venv", "node_modules", "__pycache__"}
LINK = re.compile(r"\[[^\]]*\]\(([^\s)]+)(?:\s+\"[^\"]*\")?\)")
FENCE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
CYRILLIC = re.compile(r"[\u0400-\u052f]")


def main() -> int:
    errors: list[str] = []
    documents = sorted(
        p for p in ROOT.rglob("*.md") if not SKIP_PARTS.intersection(p.parts)
    )
    links_checked = 0
    json_examples = 0

    for path in documents:
        relative = path.relative_to(ROOT).as_posix()
        text = path.read_text(encoding="utf-8")
        if not text.endswith("\n"):
            errors.append(f"{relative}: missing final newline")

        opening: str | None = None
        language = ""
        body: list[str] = []
        opening_line = 0

        for number, line in enumerate(text.splitlines(), 1):
            if CYRILLIC.search(line):
                errors.append(f"{relative}:{number}: non-English Cyrillic text")

            match = FENCE.match(line)
            if match:
                marker, info = match.groups()
                if opening is None:
                    opening, language, body = marker, info.strip().lower(), []
                    opening_line = number
                elif marker[0] == opening[0] and len(marker) >= len(opening) and not info.strip():
                    if language == "json":
                        try:
                            json.loads("\n".join(body))
                            json_examples += 1
                        except json.JSONDecodeError as exc:
                            errors.append(f"{relative}:{opening_line}: invalid JSON example: {exc.msg}")
                    opening = None
                elif opening is not None:
                    body.append(line)
                continue
            if opening is not None:
                body.append(line)
                continue

            for raw in LINK.findall(line):
                parsed = urlsplit(raw.strip("<>"))
                if parsed.scheme or parsed.netloc or not parsed.path:
                    continue
                target = (path.parent / unquote(parsed.path)).resolve()
                links_checked += 1
                if not target.is_relative_to(ROOT):
                    errors.append(f"{relative}:{number}: link escapes repository: {raw}")
                elif not target.exists():
                    errors.append(f"{relative}:{number}: missing link target: {raw}")

        if opening is not None:
            errors.append(f"{relative}:{opening_line}: unclosed code fence")

    required = [
        "AGENTS.md", "README.md", "AI_WORKFLOW_LOG.md", "CONTRIBUTING.md",
        "docs/PROJECT_STATE.md", "docs/ENGINEERING_DECISIONS.md",
        "docs/DEVELOPMENT_BACKLOG.md", "docs/JETBRAINS_WORKFLOW.md",
        ".agents/skills/caveman/SKILL.md", "THIRD_PARTY_NOTICES.md",
    ]
    for name in required:
        if not (ROOT / name).is_file():
            errors.append(f"Required entry point is missing: {name}")

    for error in errors:
        print(f"ERROR {error}", file=sys.stderr)
    print(json.dumps({
        "status": "FAIL" if errors else "PASS",
        "markdown_files": len(documents),
        "relative_links_checked": links_checked,
        "json_examples_parsed": json_examples,
        "errors": len(errors),
        "scope": "documentation only",
    }, indent=2))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
