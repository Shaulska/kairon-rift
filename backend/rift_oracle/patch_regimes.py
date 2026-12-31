"""Numeric patch horizons shared by archive, scouting and shadow draft queries."""
from dataclasses import dataclass
import re
from typing import Iterable

from .domain import DomainError
from .ops_models import PatchRegimeClass, RegimeAdmissionStatus


def parse_patch_version(patch: str) -> tuple[int, int]:
    if not isinstance(patch, str) or not re.fullmatch(r"[1-9][0-9]?\.(?:0?[1-9]|[1-9][0-9])", patch):
        raise DomainError("INVALID_SCHEMA", "Expected a numeric patch such as 27.01.", 422)
    major, minor = patch.split(".")
    return int(major), int(minor)


def canonical_patch(patch: str) -> str:
    major, minor = parse_patch_version(patch)
    return f"{major}.{minor:02d}"


def strip_patch_build(raw: str) -> str:
    if raw.count(".") == 2:
        patch, build = raw.rsplit(".", 1)
        if re.fullmatch(r"0|[1-9][0-9]{0,9}", build):
            raw = patch
    return canonical_patch(raw)


def normalize_source_patch(raw: str) -> str:
    """Normalize provider-era patch labels into the Kairon calendar-year domain."""
    if raw.count(".") == 2:
        patch, build = raw.rsplit(".", 1)
        if re.fullmatch(r"0|[1-9][0-9]{0,9}", build):
            raw = patch
    major, minor = parse_patch_version(raw)
    # Riot/Data Dragon used 15.x–24.x for game patches in calendar years
    # 2025–2034; Kairon Rift records those years as 25.x–34.x.
    if 15 <= major <= 24:
        major += 10
    return f"{major}.{minor:02d}"


def classify_patch(patch: str, override: PatchRegimeClass | None = None) -> PatchRegimeClass:
    _, minor = parse_patch_version(patch)
    if override is not None:
        if override not in ("MINOR_BALANCE", "MID_SEASON_SHIFT", "MAJOR_REGIME_RESET"):
            raise DomainError("INVALID_SCHEMA", "Unsupported patch classification.", 422)
        return override
    return "MAJOR_REGIME_RESET" if minor == 1 else "MINOR_BALANCE"


@dataclass(frozen=True)
class PatchHorizon:
    effective_from_patch: str | None
    pre_reset_excluded_count: int
    crosses_regime_reset_boundary: bool
    regime_warnings: tuple[str, ...]
    pre_reset_maps: int
    active_era_maps: int


def evaluate_patch_horizon(
    available_patches: Iterable[str | None], active_reset_patch: str | None, requested_from_patch: str | None,
) -> PatchHorizon:
    reset = parse_patch_version(active_reset_patch) if active_reset_patch is not None else None
    floor = parse_patch_version(requested_from_patch) if requested_from_patch is not None else reset
    crosses = bool(reset and floor and floor < reset)
    excluded = archival = active = 0
    for patch in available_patches:
        if patch is None:
            continue
        version = parse_patch_version(patch)
        if reset and version < reset:
            if floor and version < floor:
                excluded += 1
            else:
                archival += 1
        elif not floor or version >= floor:
            active += 1
    warnings = []
    if crosses:
        warnings.append("CROSSES_REGIME_RESET_BOUNDARY")
    if excluded or archival:
        warnings.append("PRE_RESET_ARCHIVAL")
    return PatchHorizon(requested_from_patch or active_reset_patch, excluded, crosses,
                        tuple(warnings), archival, active)


def evaluate_model_regime_status(
    model_patch_domain: str, active_reset_patch: str | None, workspace_patch: str | None,
) -> RegimeAdmissionStatus:
    versions = re.findall(r"\b[1-9][0-9]?\.(?:0?[1-9]|[1-9][0-9])\b", model_patch_domain)
    domain = list(map(parse_patch_version, versions))
    latest = max(domain, default=None)
    query = parse_patch_version(workspace_patch) if workspace_patch else None
    if active_reset_patch:
        reset = parse_patch_version(active_reset_patch)
        if (query is None or query >= reset) and (latest is None or latest < reset):
            return "MODEL_NOT_ADMITTED_NEW_REGIME"
    if query is not None and (latest is None or not min(domain) <= query <= latest):
        return "OUT_OF_DOMAIN"
    return "SAME_REGIME"
