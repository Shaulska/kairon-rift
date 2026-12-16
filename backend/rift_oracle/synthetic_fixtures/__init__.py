# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""Packaged synthetic fixture loader with repository-root fallback."""
from __future__ import annotations

from importlib import resources
from pathlib import Path

_REPO_SYNTHETIC_DIR = Path(__file__).resolve().parents[3] / "fixtures" / "synthetic"


def synthetic_fixture_bytes(name: str) -> bytes:
    """Read a synthetic fixture via importlib.resources, falling back to repo fixtures/synthetic/."""
    resource = resources.files(__package__).joinpath(name)
    if resource.is_file():
        return resource.read_bytes()
    fallback = _REPO_SYNTHETIC_DIR / name
    if fallback.is_file():
        return fallback.read_bytes()
    raise FileNotFoundError(f"Synthetic fixture resource not found: {name}")


def synthetic_fixture_text(name: str, *, encoding: str = "utf-8") -> str:
    return synthetic_fixture_bytes(name).decode(encoding)


def synthetic_fixture_path(name: str) -> Path:
    """Resolve a concrete filesystem path for streaming readers (e.g. GridArchiveReader)."""
    resource = resources.files(__package__).joinpath(name)
    if resource.is_file():
        candidate = Path(str(resource))
        if candidate.is_file():
            return candidate
    fallback = _REPO_SYNTHETIC_DIR / name
    if fallback.is_file():
        return fallback
    raise FileNotFoundError(f"Synthetic fixture resource not found: {name}")
