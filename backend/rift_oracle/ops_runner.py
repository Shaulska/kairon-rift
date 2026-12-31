# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""Stage 7 SQLite-backed autonomous ops runner, patch analyzer, and gated model registry.

Zero new external runtime dependencies: uses Python stdlib sqlite3, hashlib, json, and typing.
Never persists or logs credentials, tokens, or raw local filesystem paths in operational outputs.
"""
from __future__ import annotations

from collections.abc import Callable, Sequence
from contextlib import closing
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import time
from typing import Any, Literal, Protocol
from uuid import uuid4

from .adapters.grid.series_state import (
    LOOPFEED_SERIES_ID,
    OPEN_ACCESS_KEY_ENV,
    SERIES_ID,
    SERIES_STATE_URL,
    SeriesStateError,
    fetch_snapshot,
)
from .adapters.riot_catalog import DEFAULT_CACHE, read_catalog, refresh_catalog
from .adapters.riot_static import CatalogError, newest_build
from .ops_models import (
    AdmissionStatus,
    DiscardedGamesSummary,
    FeedHealthState,
    FeedKind,
    GateId,
    ModelGateCheck,
    ModelLifecycleStatus,
    ModelPromotionDecision,
    ModelRegistryEntry,
    OpsAlert,
    OpsAlertCode,
    OpsAlertSeverity,
    OpsCycleSummary,
    OpsFeedStatus,
    PatchBindingStatus,
    PatchRegimeRecord,
    PatchRegimeClass,
    PatchChangeItem,
    PatchImpactReport,
    PatchSyncStatus,
    PlanWindowImpactCheck,
    SeriesPatchBinding,
    OpsHealthResponse,
)
from .patch_regimes import canonical_patch, classify_patch, normalize_source_patch, parse_patch_version
from .patch_crosswalk import PatchQuery, lookup_patch


OPS_DB_FILENAME = "ops_state.sqlite"
DEFAULT_EMBARGO_HOURS = 24
DEFAULT_STALE_THRESHOLD_SECONDS = 3600
DEFAULT_TREND_MIN_SAMPLE = 20
_PATCH_BUILD = re.compile(r"[1-9][0-9]?\.(?:0?[1-9]|[1-9][0-9])\.(?:0|[1-9][0-9]{0,9})")
_SAFE_ID = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")
_ALL_REQUIRED_GATES: frozenset[str] = frozenset({"G0", "G1", "G2", "G3", "G4", "G5", "G6", "G7", "G8"})


def _build_sort_key(build: str) -> tuple[int, ...]:
    """Numeric semver sort key for Data Dragon build strings (e.g., 16.23.10 > 16.23.2)."""
    parts: list[int] = []
    for part in build.split("."):
        try:
            parts.append(int(part))
        except ValueError:
            parts.append(-1)
    return tuple(parts)


def _utc_now(now_utc: datetime | None = None) -> datetime:
    dt = now_utc or datetime.now(UTC)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _iso_utc(dt: datetime) -> str:
    return _utc_now(dt).isoformat().replace("+00:00", "Z")


def _parse_iso(value: str) -> datetime:
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _canonical_sha256(payload: Any) -> str:
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return "sha256:" + sha256(encoded).hexdigest()


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid4().hex[:12]}"


class IntakeFetchError(Exception):
    """Typed transport or entitlement failure raised by an IntakeSourceAdapter."""

    def __init__(
        self,
        code: Literal["RATE_LIMITED_429", "AUTH_EXPIRED_401", "NETWORK_DROP", "UNAVAILABLE"],
        message: str,
        *,
        retry_after_seconds: float | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.retry_after_seconds = retry_after_seconds


@dataclass(frozen=True)
class IntakeRecordInput:
    series_id: str
    revision_id: str
    payload: dict[str, Any]
    published_at_utc: str
    availability_time_utc: str | None = None
    declared_patch: str | None = None
    tournament_scope: str = "SYNTHETIC_DEMO"
    authorized: bool = True
    is_partial: bool = False
    payload_sha256: str | None = None


@dataclass(frozen=True)
class IntakeBatch:
    records: list[IntakeRecordInput]
    next_cursor: str | None
    entitlement_status: str = "SYNTHETIC_LOCAL"
    # A missing snapshot is not the same as an incremental feed with no changes.
    data_unavailable: bool = False


class IntakeSourceAdapter(Protocol):
    """Corpus-replaceable interface for incremental cursor-based data/patch intake."""

    source_name: str
    feed_kind: FeedKind
    entitlement_status: str

    def fetch_since(self, cursor: str | None, *, now_utc: datetime) -> IntakeBatch:
        ...


class SyntheticIntakeAdapter:
    """Deterministic cursor-based synthetic series feed with optional fault injection."""

    def __init__(
        self,
        *,
        source_name: str = "synthetic-grid-catalog",
        feed_kind: FeedKind = "SYNTHETIC_FEED",
        pages: dict[str | None, IntakeBatch] | None = None,
        faults: list[IntakeFetchError] | None = None,
        entitlement_status: str = "SYNTHETIC_LOCAL",
    ) -> None:
        self.source_name = source_name
        self.feed_kind = feed_kind
        self.entitlement_status = entitlement_status
        self._faults: list[IntakeFetchError] = list(faults or [])
        self.calls: int = 0
        if pages is not None:
            self._pages = dict(pages)
        else:
            self._pages = {
                None: IntakeBatch(
                    records=[
                        IntakeRecordInput(
                            series_id="syn-series-1001",
                            revision_id="rev-1",
                            payload={
                                "series_id": "syn-series-1001",
                                "format": "BO3",
                                "games": 2,
                                "patch": "16.22",
                                "status": "FINISHED",
                            },
                            published_at_utc="2026-11-28T18:00:00Z",
                            availability_time_utc="2026-11-29T18:00:00Z",
                            declared_patch="16.22",
                            tournament_scope="SYNTHETIC_CUP_SPLIT_A",
                            authorized=True,
                        ),
                        IntakeRecordInput(
                            series_id="syn-series-1002",
                            revision_id="rev-1",
                            payload={
                                "series_id": "syn-series-1002",
                                "format": "BO3",
                                "games": 3,
                                "patch": "16.23",
                                "status": "FINISHED",
                            },
                            published_at_utc="2026-12-01T18:00:00Z",
                            availability_time_utc="2026-12-02T18:00:00Z",
                            declared_patch="16.23",
                            tournament_scope="SYNTHETIC_CUP_SPLIT_A",
                            authorized=True,
                        ),
                    ],
                    next_cursor="cursor-0002",
                    entitlement_status=entitlement_status,
                ),
                "cursor-0002": IntakeBatch(
                    records=[],
                    next_cursor="cursor-0002",
                    entitlement_status=entitlement_status,
                ),
            }

    def enqueue_fault(self, error: IntakeFetchError) -> None:
        self._faults.append(error)

    def add_page(self, from_cursor: str | None, batch: IntakeBatch) -> None:
        self._pages[from_cursor] = batch

    def fetch_since(self, cursor: str | None, *, now_utc: datetime) -> IntakeBatch:
        self.calls += 1
        if self._faults:
            raise self._faults.pop(0)
        if cursor in self._pages:
            return self._pages[cursor]
        return IntakeBatch(records=[], next_cursor=cursor, entitlement_status=self.entitlement_status)


class RiotDataDragonIntakeAdapter:
    """Adapter checking Riot Data Dragon version index and snapshots via riot_catalog conventions."""

    def __init__(
        self,
        *,
        source_name: str = "riot-data-dragon",
        cache_path: Path = DEFAULT_CACHE,
        locale: str = "en_US",
        versions_fetcher: Callable[[], bytes] | None = None,
        catalog_fetcher: Callable[[str, int], bytes] | None = None,
        auto_refresh: bool = False,
    ) -> None:
        self.source_name = source_name
        self.feed_kind: FeedKind = "RIOT_DATA_DRAGON"
        self.entitlement_status = "PUBLIC_RIOT_STATIC"
        self._cache_path = cache_path
        self._locale = locale
        self._versions_fetcher = versions_fetcher
        self._catalog_fetcher = catalog_fetcher
        self._auto_refresh = auto_refresh

    def fetch_since(self, cursor: str | None, *, now_utc: datetime) -> IntakeBatch:
        if self._versions_fetcher is not None:
            try:
                raw_versions = self._versions_fetcher()
                build = newest_build(raw_versions, None)
            except CatalogError:
                raise IntakeFetchError("UNAVAILABLE", "Data Dragon version index is invalid.") from None
            except OSError:
                raise IntakeFetchError("NETWORK_DROP", "Data Dragon connection dropped.") from None
            if self._auto_refresh and self._catalog_fetcher is not None:
                try:
                    refresh_catalog(
                        self._cache_path,
                        locale=self._locale,
                        fetch=self._catalog_fetcher,
                        now=now_utc,
                    )
                except CatalogError:
                    raise IntakeFetchError("UNAVAILABLE", "Data Dragon snapshot refresh failed.") from None
            patch = build.rsplit(".", 1)[0]
            record = IntakeRecordInput(
                series_id=f"ddragon-build-{build}",
                revision_id=build,
                payload={"build": build, "patch": patch, "locale": self._locale},
                published_at_utc=_iso_utc(now_utc),
                availability_time_utc=_iso_utc(now_utc),
                declared_patch=patch,
                tournament_scope="RIOT_PUBLIC_STATIC",
                authorized=True,
            )
            return IntakeBatch(records=[record], next_cursor=build, entitlement_status=self.entitlement_status)

        view = read_catalog(self._cache_path, scope="current", locale=self._locale, now=now_utc)
        if not view.version or view.status != "ready" or not view.champions:
            return IntakeBatch(records=[], next_cursor=cursor, entitlement_status=self.entitlement_status,
                               data_unavailable=True)
        patch = view.version.rsplit(".", 1)[0]
        record = IntakeRecordInput(
            series_id=f"ddragon-build-{view.version}",
            revision_id=view.version,
            payload={
                "build": view.version,
                "patch": patch,
                "locale": view.locale,
                "champion_count": len(view.champions),
            },
            published_at_utc=view.checked_at or _iso_utc(now_utc),
            availability_time_utc=view.checked_at or _iso_utc(now_utc),
            declared_patch=patch,
            tournament_scope="RIOT_PUBLIC_STATIC",
            authorized=True,
        )
        return IntakeBatch(records=[record], next_cursor=view.version, entitlement_status=self.entitlement_status)


class GridSeriesStateIntakeAdapter:
    """Corpus-replaceable GRID Series State adapter honoring OPEN_ACCESS_KEY_ENV without leaking keys."""

    def __init__(
        self,
        *,
        series_id: str = LOOPFEED_SERIES_ID,
        source_name: str = "grid-series-state",
        api_key: str | None = None,
        snapshot_fetcher: Callable[[str, str], Any] | None = None,
        tournament_scope: str = "GRID_OPEN_ACCESS_LOOPFEED",
    ) -> None:
        if not isinstance(series_id, str) or not SERIES_ID.fullmatch(series_id):
            raise ValueError("A numeric GRID series ID is required.")
        self.source_name = source_name
        self.feed_kind: FeedKind = "GRID_SERIES_STATE"
        self.entitlement_status = "OPEN_ACCESS_SERIES_STATE"
        self._series_id = series_id
        self._api_key = api_key
        self._snapshot_fetcher = snapshot_fetcher or fetch_snapshot
        self._tournament_scope = tournament_scope
        self.endpoint_url = SERIES_STATE_URL

    def fetch_since(self, cursor: str | None, *, now_utc: datetime) -> IntakeBatch:
        key = (self._api_key if self._api_key is not None else os.environ.get(OPEN_ACCESS_KEY_ENV, "")).strip()
        if not key:
            raise IntakeFetchError(
                "AUTH_EXPIRED_401",
                f"GRID Open Access credential ({OPEN_ACCESS_KEY_ENV}) is not provisioned.",
            )
        try:
            snapshot = self._snapshot_fetcher(self._series_id, key)
        except SeriesStateError as exc:
            if exc.reason == "ACCESS_DENIED":
                raise IntakeFetchError("AUTH_EXPIRED_401", "GRID Series State rejected credentials (401/403).") from None
            if exc.reason == "RATE_LIMITED":
                raise IntakeFetchError(
                    "RATE_LIMITED_429",
                    "GRID Series State rate limit reached (429).",
                    retry_after_seconds=60.0,
                ) from None
            if exc.reason == "TRANSPORT_UNAVAILABLE":
                raise IntakeFetchError("NETWORK_DROP", "GRID Series State transport connection dropped.") from None
            raise IntakeFetchError("UNAVAILABLE", f"GRID Series State returned {exc.reason}.") from None
        payload = snapshot.model_dump(mode="json") if hasattr(snapshot, "model_dump") else dict(snapshot)
        digest = _canonical_sha256(payload)
        rev = digest.split(":", 1)[1][:12]
        record = IntakeRecordInput(
            series_id=f"grid-series-{self._series_id}",
            revision_id=rev,
            payload=payload,
            published_at_utc=_iso_utc(now_utc),
            availability_time_utc=_iso_utc(now_utc),
            declared_patch=None,
            tournament_scope=self._tournament_scope,
            authorized=True,
            payload_sha256=digest,
        )
        return IntakeBatch(records=[record], next_cursor=rev, entitlement_status=self.entitlement_status)


_OPS_SCHEMA = """
CREATE TABLE IF NOT EXISTS feed_cursors (
    source_name TEXT PRIMARY KEY,
    feed_kind TEXT NOT NULL,
    cursor TEXT,
    last_poll_at_utc TEXT,
    last_success_at_utc TEXT,
    last_error_code TEXT,
    entitlement_status TEXT NOT NULL,
    duplicate_skipped_count INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS intake_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_name TEXT NOT NULL,
    series_id TEXT NOT NULL,
    revision_id TEXT NOT NULL,
    payload_sha256 TEXT NOT NULL,
    acquired_at_utc TEXT NOT NULL,
    availability_time_utc TEXT NOT NULL,
    admission_status TEXT NOT NULL,
    quarantine_reason TEXT,
    declared_patch TEXT,
    tournament_scope TEXT NOT NULL,
    metadata_json TEXT NOT NULL,
    UNIQUE(source_name, series_id, revision_id, payload_sha256)
);

CREATE INDEX IF NOT EXISTS latest_admitted_per_feed
    ON intake_records (source_name, id DESC) WHERE admission_status = 'ADMITTED';

CREATE TABLE IF NOT EXISTS patch_snapshots (
    build TEXT PRIMARY KEY,
    patch TEXT NOT NULL,
    locale TEXT NOT NULL,
    observed_at_utc TEXT NOT NULL,
    manifest_sha256 TEXT NOT NULL,
    is_hotfix INTEGER NOT NULL DEFAULT 0,
    payload_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS patch_reports (
    report_id TEXT PRIMARY KEY,
    from_build TEXT NOT NULL,
    to_build TEXT NOT NULL,
    as_of_cutoff_utc TEXT NOT NULL,
    generated_at_utc TEXT NOT NULL,
    report_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS series_patch_bindings (
    series_id TEXT PRIMARY KEY,
    tournament_scope TEXT NOT NULL,
    declared_patch TEXT,
    verified_build TEXT,
    binding_status TEXT NOT NULL,
    cutoff_utc TEXT NOT NULL,
    reason TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS model_registry (
    model_id TEXT NOT NULL,
    version TEXT NOT NULL,
    target_domain TEXT NOT NULL,
    patch_domain TEXT NOT NULL,
    status TEXT NOT NULL,
    weights_sha256 TEXT NOT NULL,
    dataset_version TEXT NOT NULL,
    feature_version TEXT NOT NULL,
    as_of_cutoff_utc TEXT NOT NULL,
    registered_at_utc TEXT NOT NULL,
    promoted_at_utc TEXT,
    retired_at_utc TEXT,
    prequential_updates_count INTEGER NOT NULL DEFAULT 0,
    prequential_last_refresh_utc TEXT,
    frozen_parameters INTEGER NOT NULL DEFAULT 1,
    independent_review_completed INTEGER NOT NULL DEFAULT 0,
    gate_results_json TEXT NOT NULL DEFAULT '[]',
    prequential_state_json TEXT NOT NULL DEFAULT '{}',
    PRIMARY KEY(model_id, version)
);

CREATE TABLE IF NOT EXISTS model_promotion_decisions (
    decision_id TEXT PRIMARY KEY,
    model_id TEXT NOT NULL,
    candidate_version TEXT NOT NULL,
    decision TEXT NOT NULL,
    resulting_status TEXT NOT NULL,
    active_version TEXT,
    fallback_mode TEXT NOT NULL,
    serving_admission TEXT NOT NULL,
    failed_gates_json TEXT NOT NULL,
    gate_results_json TEXT NOT NULL,
    diagnostic_artifact_id TEXT NOT NULL,
    diagnostic_payload_json TEXT NOT NULL,
    decided_at_utc TEXT NOT NULL,
    reason TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS calculation_snapshots (
    snapshot_id TEXT PRIMARY KEY,
    model_id TEXT NOT NULL,
    model_version TEXT NOT NULL,
    context_hash TEXT NOT NULL,
    created_at_utc TEXT NOT NULL,
    output_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS patch_regimes (
    era_id TEXT NOT NULL,
    reset_patch TEXT PRIMARY KEY,
    ddragon_build TEXT,
    regime_class TEXT NOT NULL,
    detected_at_utc TEXT NOT NULL,
    applies_as_default_floor INTEGER NOT NULL,
    status TEXT NOT NULL,
    notes TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ops_alerts (
    alert_id TEXT PRIMARY KEY,
    code TEXT NOT NULL,
    severity TEXT NOT NULL,
    source_name TEXT NOT NULL,
    message TEXT NOT NULL,
    created_at_utc TEXT NOT NULL,
    resolved INTEGER NOT NULL DEFAULT 0,
    metadata_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS ops_metadata (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ops_discarded_games (
    game_id TEXT PRIMARY KEY,
    source_name TEXT NOT NULL,
    reason TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 1,
    max_attempts INTEGER NOT NULL DEFAULT 4,
    first_failed_at_utc TEXT NOT NULL,
    last_failed_at_utc TEXT NOT NULL,
    next_retry_at_utc TEXT,
    status TEXT NOT NULL CHECK (status IN ('PENDING_RETRY', 'EXHAUSTED', 'RECOVERED'))
);
"""


def _connect_ops_db(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        os.chmod(db_path.parent, 0o700)
    except OSError:
        pass
    # F17: Atomically pre-create SQLite file with 0o600 permissions before sqlite3 opens it.
    fd = os.open(db_path, os.O_CREAT | os.O_RDWR, 0o600)
    os.close(fd)
    conn = sqlite3.connect(db_path, timeout=5.0)
    conn.row_factory = sqlite3.Row
    conn.executescript(_OPS_SCHEMA)
    try:
        os.chmod(db_path, 0o600)
    except OSError:
        pass
    return conn


def _connect_ops_db_ro(db_path: Path) -> sqlite3.Connection:
    """Open an existing ops SQLite database strictly read-only without creating files or running DDL (F9)."""
    uri = db_path.resolve().as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=5.0)
    conn.row_factory = sqlite3.Row
    return conn


def _validate_record(record: IntakeRecordInput) -> str | None:
    if not record.authorized:
        return "UNAUTHORIZED_SOURCE_RECORD"
    if record.is_partial:
        return "PARTIAL_PAYLOAD_QUARANTINED"
    if not record.series_id or not _SAFE_ID.fullmatch(record.series_id):
        return "INVALID_SERIES_ID"
    if not record.revision_id or not _SAFE_ID.fullmatch(record.revision_id):
        return "INVALID_REVISION_ID"
    if not isinstance(record.payload, dict) or not record.payload:
        return "EMPTY_OR_INVALID_PAYLOAD"
    try:
        _parse_iso(record.published_at_utc)
        if record.availability_time_utc is not None:
            _parse_iso(record.availability_time_utc)
    except ValueError:
        return "INVALID_TIMESTAMP"
    return None


class PatchAnalyzer:
    """Versioned patch snapshot comparator and series-to-patch binder."""

    def __init__(self, db_path: Path, *, read_only: bool = False) -> None:
        self._db_path = db_path
        self._read_only = read_only
        if not read_only:
            with closing(_connect_ops_db(self._db_path)):
                pass

    @staticmethod
    def _regime_record(row: sqlite3.Row) -> PatchRegimeRecord:
        return PatchRegimeRecord(**{**dict(row), "applies_as_default_floor": bool(row["applies_as_default_floor"])})

    def list_regimes(self) -> list[PatchRegimeRecord]:
        if self._read_only and not self._db_path.exists():
            return []
        connector = _connect_ops_db_ro if self._read_only else _connect_ops_db
        with closing(connector(self._db_path)) as conn:
            # Existing read-only Stage 7 databases may predate this table.
            if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='patch_regimes'").fetchone():
                return []
            rows = conn.execute("SELECT * FROM patch_regimes").fetchall()
        records = [self._regime_record(row) for row in rows]
        return sorted(records, key=lambda r: parse_patch_version(r.reset_patch), reverse=True)

    def get_active_regime(self) -> PatchRegimeRecord | None:
        return next((r for r in self.list_regimes() if r.status == "ACTIVE"), None)

    def register_patch_regime(
        self, *, reset_patch: str, regime_class: PatchRegimeClass, detected_at_utc: str,
        ddragon_build: str | None = None, notes: str = "", era_id: str | None = None,
    ) -> PatchRegimeRecord:
        if self._read_only:
            raise PermissionError("Read-only ops store")
        with closing(_connect_ops_db(self._db_path)) as conn:
            conn.execute("BEGIN IMMEDIATE")
            record = self._record_regime(conn, reset_patch, ddragon_build, detected_at_utc, regime_class, notes, era_id)
            conn.commit()
            return record

    def register_dragon_history(self, builds: list[str], *, observed_at_utc: str) -> None:
        """Publish a whole validated version index without replacing operator decisions."""
        if self._read_only:
            raise PermissionError("Read-only ops store")
        with closing(_connect_ops_db(self._db_path)) as conn:
            conn.execute("BEGIN IMMEDIATE")
            for build in builds:
                self._record_regime(
                    conn, normalize_source_patch(build), build, observed_at_utc, None,
                    "Riot Data Dragon versions index. Season boundaries use Kairon's X.01 rule.",
                )
            conn.execute("INSERT OR REPLACE INTO ops_metadata (key, value) VALUES (?, ?)",
                         ("dragon_index_checked_at", observed_at_utc))
            conn.commit()

    def _record_regime(
        self, conn: sqlite3.Connection, patch: str, build: str | None, detected: str,
        override: PatchRegimeClass | None, notes: str, era_id: str | None = None,
    ) -> PatchRegimeRecord:
        major, minor = parse_patch_version(patch)
        patch = f"{major}.{minor:02d}"
        if build is not None and (
            not _PATCH_BUILD.fullmatch(build)
            or (parse_patch_version(build.rsplit(".", 1)[0]) != (major, minor)
                and normalize_source_patch(build) != patch)
        ):
            raise ValueError("Patch and build disagree")
        kind = classify_patch(patch, override)
        previous = conn.execute("SELECT * FROM patch_regimes WHERE reset_patch=?", (patch,)).fetchone()
        if previous and (override is None or previous["regime_class"] == kind):
            if previous["ddragon_build"] is None and build is not None:
                conn.execute("UPDATE patch_regimes SET ddragon_build=? WHERE reset_patch=?", (build, patch))
                previous = conn.execute("SELECT * FROM patch_regimes WHERE reset_patch=?", (patch,)).fetchone()
            return self._regime_record(previous)
        if previous and build is None:
            build = previous["ddragon_build"]
        if previous and previous["regime_class"] == "MAJOR_REGIME_RESET":
            raise ValueError("Cannot erase a recorded reset")
        reset = kind == "MAJOR_REGIME_RESET"
        current = conn.execute("SELECT reset_patch FROM patch_regimes WHERE status='ACTIVE'").fetchone()
        opens = reset and (not current or (major, minor) > parse_patch_version(current[0]))
        if era_id is not None:
            era = era_id
        elif reset:
            season = f"20{major:02d}" if major >= 25 else f"S{major}"
            era = f"{season}-S1" if minor == 1 else f"{season}-P{minor:02d}"
        else:
            eras = conn.execute("SELECT reset_patch, era_id FROM patch_regimes WHERE regime_class='MAJOR_REGIME_RESET'")
            era = max(((parse_patch_version(r[0]), r[1]) for r in eras if parse_patch_version(r[0]) < (major, minor)),
                      default=((0, 0), "UNASSIGNED"))[1]
        record = PatchRegimeRecord(
            era_id=era, reset_patch=patch, ddragon_build=build, regime_class=kind,
            detected_at_utc=detected, applies_as_default_floor=opens,
            status="ACTIVE" if opens else "ARCHIVED" if reset else "RECORDED", notes=notes,
        )
        if reset:
            # Late snapshots can precede already recorded minor patches. Rebind only
            # until the next reset, without changing any historical workspace.
            later = conn.execute("SELECT reset_patch, regime_class FROM patch_regimes").fetchall()
            for row in sorted(later, key=lambda r: parse_patch_version(r[0])):
                if parse_patch_version(row[0]) <= (major, minor):
                    continue
                if row[1] == "MAJOR_REGIME_RESET":
                    break
                conn.execute("UPDATE patch_regimes SET era_id=? WHERE reset_patch=?", (era, row[0]))
        if opens:
            conn.execute("UPDATE patch_regimes SET status='ARCHIVED', applies_as_default_floor=0 WHERE status='ACTIVE'")
            self._insert_alert(conn, code="MAJOR_REGIME_RESET_OPENED", severity="WARNING",
                               source_name="PatchAnalyzer", created_at_utc=detected,
                               message=f"{era} opens at {patch}. Earlier priors are archival.",
                               metadata={"era_id": era, "reset_patch": patch})
        conn.execute("""INSERT OR REPLACE INTO patch_regimes
            (era_id, reset_patch, ddragon_build, regime_class, detected_at_utc, applies_as_default_floor, status, notes)
            VALUES (:era_id, :reset_patch, :ddragon_build, :regime_class, :detected_at_utc, :applies_as_default_floor, :status, :notes)""",
                     record.model_dump())
        return record

    def register_snapshot(
        self,
        *,
        build: str,
        locale: str = "en_US",
        observed_at_utc: str,
        champions: dict[str, dict[str, Any]],
        is_hotfix: bool = False,
        regime_class: PatchRegimeClass | None = None,
    ) -> str:
        if self._read_only:
            raise PermissionError("Read-only ops store")
        patch = build.rsplit(".", 1)[0]
        if not _PATCH_BUILD.fullmatch(build):
            raise ValueError("Invalid Data Dragon build identifier")
        digest = _canonical_sha256({"build": build, "locale": locale, "champions": champions, "is_hotfix": is_hotfix})
        with closing(_connect_ops_db(self._db_path)) as conn:
            conn.execute(
                """
                INSERT INTO patch_snapshots (build, patch, locale, observed_at_utc, manifest_sha256, is_hotfix, payload_json)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(build) DO UPDATE SET
                    observed_at_utc=excluded.observed_at_utc,
                    manifest_sha256=excluded.manifest_sha256,
                    is_hotfix=excluded.is_hotfix,
                    payload_json=excluded.payload_json
                """,
                (
                    build,
                    patch,
                    locale,
                    observed_at_utc,
                    digest,
                    1 if is_hotfix else 0,
                    json.dumps(champions, ensure_ascii=False, sort_keys=True),
                ),
            )
            self._record_regime(conn, patch, build, observed_at_utc, regime_class, "")
            conn.commit()
        return digest

    def seed_known_patch_pair(self) -> tuple[str, str]:
        """Seed the reviewed repository patch pair 16.22.1 -> 16.23.1 (Syndra E cooldown + Orianna control)."""
        self.register_snapshot(
            build="16.22.1",
            observed_at_utc="2026-11-18T12:00:00Z",
            champions={
                "Syndra": {
                    "id": "Syndra",
                    "key": "134",
                    "spells": {"SyndraE": {"cooldown_rank1_s": 15}},
                },
                "Orianna": {
                    "id": "Orianna",
                    "key": "61",
                    "spells": {"OrianaIzunaCommand": {"cooldown_rank1_s": 6}},
                },
            },
        )
        self.register_snapshot(
            build="16.23.1",
            observed_at_utc="2026-12-03T18:00:00Z",
            champions={
                "Syndra": {
                    "id": "Syndra",
                    "key": "134",
                    "spells": {"SyndraE": {"cooldown_rank1_s": 17}},
                },
                "Orianna": {
                    "id": "Orianna",
                    "key": "61",
                    "spells": {"OrianaIzunaCommand": {"cooldown_rank1_s": 6}},
                },
            },
        )
        return ("16.22.1", "16.23.1")

    def bind_series_to_patch(
        self,
        *,
        series_id: str,
        tournament_scope: str,
        declared_patch: str | None,
        cutoff_utc: str,
        hotfix_active: bool = False,
        tournament_patch_verified: bool = True,
    ) -> tuple[SeriesPatchBinding, OpsAlert | None]:
        cutoff_dt = _parse_iso(cutoff_utc)
        alert: OpsAlert | None = None
        verified_build: str | None = None
        binding_status: PatchBindingStatus
        reason: str

        with closing(_connect_ops_db(self._db_path)) as conn:
            if not declared_patch or not tournament_patch_verified:
                binding_status = "PENDING_UNKNOWN_TOURNAMENT_PATCH"
                reason = (
                    "Tournament competition patch is unknown or unverified; "
                    "refusing to guess the latest public Data Dragon build."
                )
                alert = self._insert_alert(
                    conn,
                    code="UNKNOWN_TOURNAMENT_PATCH",
                    severity="WARNING",
                    source_name="patch-analyzer",
                    message=f"Series {series_id} has unverified competition patch ({declared_patch or 'UNKNOWN'}).",
                    created_at_utc=cutoff_utc,
                    metadata={"series_id": series_id, "tournament_scope": tournament_scope},
                )
            else:
                version = parse_patch_version(declared_patch)
                rows = conn.execute("SELECT build, patch, observed_at_utc, is_hotfix FROM patch_snapshots")
                available = sorted(
                    (r for r in rows if parse_patch_version(r["patch"]) == version
                     and _parse_iso(r["observed_at_utc"]) <= cutoff_dt),
                    key=lambda r: _build_sort_key(str(r["build"])),
                    reverse=True,
                )
                if not available:
                    binding_status = "PENDING_LATE_DDRAGON"
                    reason = (
                        f"Competition patch {declared_patch} has no verified Data Dragon snapshot "
                        f"available at cutoff {cutoff_utc}; marked pending late Data Dragon release."
                    )
                    alert = self._insert_alert(
                        conn,
                        code="LATE_DATA_DRAGON_RELEASE",
                        severity="WARNING",
                        source_name="patch-analyzer",
                        message=f"No Data Dragon snapshot available for patch {declared_patch} at cutoff {cutoff_utc}.",
                        created_at_utc=cutoff_utc,
                        metadata={"series_id": series_id, "declared_patch": declared_patch},
                    )
                elif hotfix_active:
                    hotfix_rows = [r for r in available if bool(r["is_hotfix"])]
                    if not hotfix_rows:
                        binding_status = "PENDING_HOTFIX"
                        verified_build = str(available[0]["build"])
                        reason = (
                            f"Mid-patch hotfix flagged on patch {declared_patch} without a verified "
                            f"post-hotfix snapshot at cutoff {cutoff_utc}; mechanic diff held pending."
                        )
                    else:
                        binding_status = "VERIFIED"
                        verified_build = str(hotfix_rows[0]["build"])
                        reason = (
                            f"Bound series {series_id} to verified hotfix Data Dragon build {verified_build} "
                            f"matching competition patch {declared_patch} as of {cutoff_utc}."
                        )
                else:
                    binding_status = "VERIFIED"
                    verified_build = str(available[0]["build"])
                    reason = (
                        f"Bound series {series_id} to verified Data Dragon build {verified_build} "
                        f"matching competition patch {declared_patch} as of {cutoff_utc}."
                    )

            binding = SeriesPatchBinding(
                series_id=series_id,
                tournament_scope=tournament_scope,
                declared_patch=declared_patch,
                verified_build=verified_build,
                binding_status=binding_status,
                cutoff_utc=cutoff_utc,
                reason=reason,
            )
            conn.execute(
                """
                INSERT INTO series_patch_bindings
                    (series_id, tournament_scope, declared_patch, verified_build, binding_status, cutoff_utc, reason)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(series_id) DO UPDATE SET
                    tournament_scope=excluded.tournament_scope,
                    declared_patch=excluded.declared_patch,
                    verified_build=excluded.verified_build,
                    binding_status=excluded.binding_status,
                    cutoff_utc=excluded.cutoff_utc,
                    reason=excluded.reason
                """,
                (
                    binding.series_id,
                    binding.tournament_scope,
                    binding.declared_patch,
                    binding.verified_build,
                    binding.binding_status,
                    binding.cutoff_utc,
                    binding.reason,
                ),
            )
            conn.commit()
        return binding, alert

    def analyze_patch_pair(
        self,
        from_build: str,
        to_build: str,
        *,
        as_of_cutoff_utc: str,
        observed_trends: Sequence[dict[str, Any]] | None = None,
        series_inputs: Sequence[dict[str, Any]] | None = None,
        now_utc: datetime | None = None,
    ) -> PatchImpactReport:
        cutoff_dt = _parse_iso(as_of_cutoff_utc)
        generated_at = _iso_utc(_utc_now(now_utc))
        with closing(_connect_ops_db(self._db_path)) as conn:
            row_from = conn.execute("SELECT * FROM patch_snapshots WHERE build = ?", (from_build,)).fetchone()
            row_to = conn.execute("SELECT * FROM patch_snapshots WHERE build = ?", (to_build,)).fetchone()
            if row_from is None or row_to is None:
                raise ValueError(f"Patch snapshots {from_build} and {to_build} must be registered before diffing.")
            from_observed_utc = str(row_from["observed_at_utc"])
            from_observed_dt = _parse_iso(from_observed_utc)
            if cutoff_dt < from_observed_dt:
                raise ValueError(
                    f"as_of_cutoff_utc ({as_of_cutoff_utc}) precedes from_build {from_build} observation ({from_observed_utc})."
                )
            from_data = json.loads(row_from["payload_json"])
            to_observed_utc = str(row_to["observed_at_utc"])
            to_observed_dt = _parse_iso(to_observed_utc)
            post_cutoff_visible = cutoff_dt >= to_observed_dt
            # F15 AS_KNOWN_THEN: never read target build payload when cutoff precedes to_build observation.
            to_data = json.loads(row_to["payload_json"]) if post_cutoff_visible else None

        official_changes: list[PatchChangeItem] = []
        early_hypotheses: list[PatchChangeItem] = []
        plan_checks: list[PlanWindowImpactCheck] = []

        if post_cutoff_visible and to_data is not None:
            for champ_id in sorted(set(from_data.keys()) | set(to_data.keys())):
                before_spells = (from_data.get(champ_id) or {}).get("spells") or {}
                after_spells = (to_data.get(champ_id) or {}).get("spells") or {}
                for spell_id in sorted(set(before_spells.keys()) | set(after_spells.keys())):
                    before_cd = (before_spells.get(spell_id) or {}).get("cooldown_rank1_s")
                    after_cd = (after_spells.get(spell_id) or {}).get("cooldown_rank1_s")
                    if before_cd != after_cd:
                        # Cross-check with reviewed patch_crosswalk receipt when matching Syndra 16.23.1.
                        source_ref = f"ddragon:{from_build}->{to_build}"
                        if champ_id == "Syndra" and to_build == "16.23.1":
                            cw = lookup_patch(
                                PatchQuery(
                                    cutoff=as_of_cutoff_utc,
                                    official_label="26.23",
                                    source_build="16.23.1",
                                    mode="CLASSIC",
                                    scope="PUBLIC_PATCH",
                                )
                            )
                            if cw.status == "VERIFIED" and cw.evidence is not None:
                                source_ref = f"reviewed-crosswalk:{cw.evidence.evidence_id}"
                        official_changes.append(
                            PatchChangeItem(
                                change_id=f"chg-{champ_id.lower()}-{spell_id.lower()}",
                                tier="OFFICIAL_VERIFIED_CHANGE",
                                champion_id=champ_id,
                                mechanic=f"{champ_id} {spell_id} rank-1 base cooldown",
                                before_value=f"{before_cd}s",
                                after_value=f"{after_cd}s",
                                source_ref=source_ref,
                                observed_at_utc=to_observed_utc,
                                cutoff_utc=as_of_cutoff_utc,
                                decision_link="mid_reengage_16s_window",
                                resolved=True,
                            )
                        )
                        early_hypotheses.append(
                            PatchChangeItem(
                                change_id=f"hyp-{champ_id.lower()}-{spell_id.lower()}",
                                tier="EARLY_HYPOTHESIS",
                                champion_id=champ_id,
                                mechanic=(
                                    f"Early trade re-engage window at t=16s loses guaranteed second {spell_id} "
                                    f"cast ({before_cd}s -> {after_cd}s) without ability haste."
                                ),
                                before_value="second_cast_ready_at_16s=True",
                                after_value="second_cast_ready_at_16s=False",
                                source_ref=source_ref,
                                observed_at_utc=to_observed_utc,
                                cutoff_utc=as_of_cutoff_utc,
                                decision_link="plan_prerequisite:mid_priority_reengage_16s",
                                uncertainty_note="Mechanic-linked hypothesis only; pro pick/ban shift requires eligible post-patch games.",
                                resolved=True,
                            )
                        )
                        plan_checks.append(
                            PlanWindowImpactCheck(
                                check_id=f"impact-{champ_id.lower()}-16s",
                                plan_or_window_ref="plan:mid_reengage_16s_window",
                                affected=True,
                                reason=(
                                    f"{champ_id} {spell_id} rank-1 cooldown increased from {before_cd}s to {after_cd}s "
                                    f"in {to_build}, invalidating a 16s re-engage prerequisite with 0 ability haste."
                                ),
                                before_condition=f"{before_cd}s <= 16s (second cast ready)",
                                after_condition=f"{after_cd}s > 16s (second cast NOT ready; delay or hold)",
                                unaffected_alternative="Keep mid river vision via existing ward and hold E until 17s+.",
                            )
                        )

        # Always include one explicit unaffected comparison strictly honoring AS_KNOWN_THEN cutoff.
        ori_before = ((from_data.get("Orianna") or {}).get("spells") or {}).get("OrianaIzunaCommand", {}).get("cooldown_rank1_s", 6)
        if post_cutoff_visible and to_data is not None:
            ori_after = ((to_data.get("Orianna") or {}).get("spells") or {}).get("OrianaIzunaCommand", {}).get("cooldown_rank1_s", 6)
            ori_changed = ori_before != ori_after
            ori_reason = (
                f"Orianna Q rank-1 cooldown ({ori_before}s -> {ori_after}s) changed between {from_build} and {to_build} as of {as_of_cutoff_utc}."
                if ori_changed
                else f"Orianna Q rank-1 cooldown ({ori_before}s -> {ori_after}s) and mid ward-hold fallback "
                f"are unchanged between {from_build} and {to_build} as of {as_of_cutoff_utc}."
            )
            ori_after_cond = f"Orianna Q rank-1 cooldown = {ori_after}s; hold mid ward"
        else:
            ori_changed = False
            ori_reason = (
                f"Orianna Q rank-1 cooldown is {ori_before}s in {from_build}; target build {to_build} "
                f"is not yet observed as of {as_of_cutoff_utc} (AS_KNOWN_THEN)."
            )
            ori_after_cond = f"Pending {to_build} observation after {as_of_cutoff_utc} (AS_KNOWN_THEN)"
        plan_checks.append(
            PlanWindowImpactCheck(
                check_id="impact-orianna-control-unaffected",
                plan_or_window_ref="plan:mid_vision_hold_alternative",
                affected=ori_changed,
                reason=ori_reason,
                before_condition=f"Orianna Q rank-1 cooldown = {ori_before}s; hold mid ward",
                after_condition=ori_after_cond,
                unaffected_alternative="Retain existing mid-ward control line without altering prerequisite timing.",
            )
        )

        trends: list[PatchChangeItem] = []
        for idx, raw_trend in enumerate(observed_trends or (), start=1):
            sample_n = int(raw_trend.get("sample_size", 0))
            trend_cutoff = str(raw_trend.get("cutoff_utc", as_of_cutoff_utc))
            if _parse_iso(trend_cutoff) > cutoff_dt:
                continue
            sufficient = sample_n >= DEFAULT_TREND_MIN_SAMPLE
            trends.append(
                PatchChangeItem(
                    change_id=str(raw_trend.get("change_id") or f"trend-{idx:02d}"),
                    tier="LATER_OBSERVED_TREND",
                    champion_id=raw_trend.get("champion_id"),
                    mechanic=str(raw_trend.get("mechanic", "Post-patch observed draft/objective frequency")),
                    before_value=raw_trend.get("before_value"),
                    after_value=raw_trend.get("after_value") if sufficient else "UNRESOLVED_INSUFFICIENT_SUPPORT",
                    source_ref=str(raw_trend.get("source_ref", "observed-pro-cohort")),
                    observed_at_utc=trend_cutoff,
                    cutoff_utc=as_of_cutoff_utc,
                    decision_link=raw_trend.get("decision_link"),
                    sample_size=sample_n,
                    uncertainty_note=(
                        f"n={sample_n} eligible games; meets minimum descriptive support ({DEFAULT_TREND_MIN_SAMPLE})."
                        if sufficient
                        else f"INSUFFICIENT_SUPPORT_UNRESOLVED: n={sample_n} < {DEFAULT_TREND_MIN_SAMPLE} eligible games; wide uncertainty, trend kept unresolved."
                    ),
                    resolved=sufficient,
                )
            )

        bindings: list[SeriesPatchBinding] = []
        for entry in series_inputs or ():
            raw_entry_cutoff = str(entry.get("cutoff_utc", as_of_cutoff_utc))
            # F15: Clamp series_input cutoff to report as_of_cutoff_utc so bindings cannot peek into the future.
            effective_entry_cutoff = raw_entry_cutoff if _parse_iso(raw_entry_cutoff) <= cutoff_dt else as_of_cutoff_utc
            binding, _ = self.bind_series_to_patch(
                series_id=str(entry["series_id"]),
                tournament_scope=str(entry.get("tournament_scope", "SYNTHETIC_CUP")),
                declared_patch=entry.get("declared_patch"),
                cutoff_utc=effective_entry_cutoff,
                hotfix_active=bool(entry.get("hotfix_active", False)),
                tournament_patch_verified=bool(entry.get("tournament_patch_verified", True)),
            )
            bindings.append(binding)

        report = PatchImpactReport(
            report_id=_new_id("patch-report"),
            from_build=from_build,
            to_build=to_build,
            from_patch=from_build.rsplit(".", 1)[0],
            to_patch=to_build.rsplit(".", 1)[0],
            generated_at_utc=generated_at,
            as_of_cutoff_utc=as_of_cutoff_utc,
            official_verified_changes=official_changes,
            early_hypotheses=early_hypotheses,
            later_observed_trends=trends,
            plan_window_checks=plan_checks,
            series_bindings=bindings,
            historical_cutoff_preserved=True,
            serving_admission="MODEL_NOT_ADMITTED",
        )
        with closing(_connect_ops_db(self._db_path)) as conn:
            conn.execute(
                """
                INSERT INTO patch_reports (report_id, from_build, to_build, as_of_cutoff_utc, generated_at_utc, report_json)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    report.report_id,
                    report.from_build,
                    report.to_build,
                    report.as_of_cutoff_utc,
                    report.generated_at_utc,
                    report.model_dump_json(),
                ),
            )
            conn.commit()
        return report

    def sync_status(self, *, now_utc: datetime | None = None) -> PatchSyncStatus:
        if self._read_only and not self._db_path.is_file():
            return PatchSyncStatus()
        connector = _connect_ops_db_ro if self._read_only else _connect_ops_db
        with closing(connector(self._db_path)) as conn:
            snap_rows = conn.execute(
                "SELECT build, patch, observed_at_utc FROM patch_snapshots"
            ).fetchall()
            snap_row = max(snap_rows, key=lambda r: _build_sort_key(str(r["build"]))) if snap_rows else None
            counts = conn.execute(
                """
                SELECT
                    SUM(CASE WHEN binding_status = 'VERIFIED' THEN 1 ELSE 0 END) AS bound_cnt,
                    SUM(CASE WHEN binding_status != 'VERIFIED' THEN 1 ELSE 0 END) AS pending_cnt,
                    SUM(CASE WHEN binding_status = 'PENDING_HOTFIX' THEN 1 ELSE 0 END) AS hotfix_cnt,
                    SUM(CASE WHEN binding_status = 'PENDING_UNKNOWN_TOURNAMENT_PATCH' THEN 1 ELSE 0 END) AS unknown_cnt,
                    SUM(CASE WHEN binding_status = 'PENDING_LATE_DDRAGON' THEN 1 ELSE 0 END) AS late_cnt
                FROM series_patch_bindings
                """
            ).fetchone()
        return PatchSyncStatus(
            current_verified_patch=canonical_patch(snap_row["patch"]) if snap_row else None,
            latest_ddragon_build=str(snap_row["build"]) if snap_row else None,
            pending_hotfix_count=int(counts["hotfix_cnt"] or 0),
            unknown_tournament_patch_count=int(counts["unknown_cnt"] or 0),
            late_ddragon_release_count=int(counts["late_cnt"] or 0),
            last_checked_at_utc=str(snap_row["observed_at_utc"]) if snap_row else None,
            bound_series_count=int(counts["bound_cnt"] or 0),
            pending_series_count=int(counts["pending_cnt"] or 0),
        )

    @staticmethod
    def _insert_alert(
        conn: sqlite3.Connection,
        *,
        code: OpsAlertCode,
        severity: OpsAlertSeverity,
        source_name: str,
        message: str,
        created_at_utc: str,
        metadata: dict[str, Any] | None = None,
    ) -> OpsAlert:
        alert = OpsAlert(
            alert_id=_new_id("alert"),
            code=code,
            severity=severity,
            source_name=source_name,
            message=message,
            created_at_utc=created_at_utc,
            resolved=False,
            metadata=metadata or {},
        )
        conn.execute(
            """
            INSERT INTO ops_alerts (alert_id, code, severity, source_name, message, created_at_utc, resolved, metadata_json)
            VALUES (?, ?, ?, ?, ?, ?, 0, ?)
            """,
            (
                alert.alert_id,
                alert.code,
                alert.severity,
                alert.source_name,
                alert.message,
                alert.created_at_utc,
                json.dumps(alert.metadata, ensure_ascii=False, sort_keys=True),
            ),
        )
        return alert


@dataclass(frozen=True)
class GateEvaluationInput:
    """Inputs for the G0-G8 model admission checklist."""

    provenance_verified: bool
    target_data_valid: bool
    temporal_split_ok: bool
    leakage_free: bool
    delta_log_loss: float | None
    max_delta_log_loss: float = -0.01
    ece: float | None = None
    max_ece: float = 0.04
    multiclass_calibration_verified: bool = False
    coverage: float | None = None
    min_coverage: float = 0.80
    support_series: int | None = None
    min_support_series: int = 30
    subgroup_guardrails_passed: bool = False
    p95_latency_ms: float | None = None
    latency_budget_ms: float = 100.0
    independent_review_completed: bool = False
    diagnostic_notes: dict[str, Any] = field(default_factory=dict)


_ALL_REQUIRED_GATES = frozenset({"G0", "G1", "G2", "G3", "G4", "G5", "G6", "G7", "G8"})


def _measured(value: float | None) -> bool:
    return type(value) in (float, int) and math.isfinite(value)


def _safe_metric_float(value: float | None) -> float | str | None:
    return value if value is None or _measured(value) else str(value)


class ModelRegistryService:
    """Versioned model registry separating frozen prequential refresh from G0-G8 gated promotion."""

    def __init__(self, db_path: Path, *, read_only: bool = False) -> None:
        self._db_path = db_path
        self._read_only = read_only
        if not self._read_only:
            with closing(_connect_ops_db(self._db_path)):
                pass

    def register_model(
        self,
        *,
        model_id: str,
        version: str,
        target_domain: str,
        patch_domain: str,
        weights_sha256: str,
        dataset_version: str,
        feature_version: str,
        as_of_cutoff_utc: str,
        status: ModelLifecycleStatus = "PROPOSED",
        independent_review_completed: bool = False,
        now_utc: datetime | None = None,
    ) -> ModelRegistryEntry:
        if status == "VALIDATED_FOR_SPECIFIC_USE":
            raise ValueError(
                "Models cannot be registered directly as VALIDATED_FOR_SPECIFIC_USE; "
                "register as PROPOSED/EXPERIMENTAL and pass evaluate_and_gate_promotion (G0-G8)."
            )
        now_iso = _iso_utc(_utc_now(now_utc))
        entry = ModelRegistryEntry(
            model_id=model_id,
            version=version,
            target_domain=target_domain,
            patch_domain=patch_domain,
            status=status,
            weights_sha256=weights_sha256,
            dataset_version=dataset_version,
            feature_version=feature_version,
            as_of_cutoff_utc=as_of_cutoff_utc,
            registered_at_utc=now_iso,
            promoted_at_utc=None,
            retired_at_utc=now_iso if status == "RETIRED" else None,
            prequential_updates_count=0,
            prequential_last_refresh_utc=None,
            frozen_parameters=True,
            independent_review_completed=independent_review_completed,
            gate_results=[],
        )
        with closing(_connect_ops_db(self._db_path)) as conn:
            conn.execute(
                """
                INSERT INTO model_registry (
                    model_id, version, target_domain, patch_domain, status, weights_sha256,
                    dataset_version, feature_version, as_of_cutoff_utc, registered_at_utc,
                    promoted_at_utc, retired_at_utc, prequential_updates_count,
                    prequential_last_refresh_utc, frozen_parameters, independent_review_completed,
                    gate_results_json, prequential_state_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entry.model_id,
                    entry.version,
                    entry.target_domain,
                    entry.patch_domain,
                    entry.status,
                    entry.weights_sha256,
                    entry.dataset_version,
                    entry.feature_version,
                    entry.as_of_cutoff_utc,
                    entry.registered_at_utc,
                    entry.promoted_at_utc,
                    entry.retired_at_utc,
                    0,
                    None,
                    1,
                    1 if entry.independent_review_completed else 0,
                    "[]",
                    json.dumps({"observations": 0, "weights_frozen": True}, sort_keys=True),
                ),
            )
            conn.commit()
        return entry

    def refresh_prequential_state(
        self,
        model_id: str,
        version: str,
        *,
        new_observations_count: int,
        prior_delta: dict[str, int] | None = None,
        now_utc: datetime | None = None,
    ) -> ModelRegistryEntry:
        """Update runtime prequential counts/priors WITHOUT modifying frozen global weights or admission status."""
        if new_observations_count < 0:
            raise ValueError("new_observations_count must be non-negative.")
        now_iso = _iso_utc(_utc_now(now_utc))
        with closing(_connect_ops_db(self._db_path)) as conn:
            row = conn.execute(
                "SELECT * FROM model_registry WHERE model_id = ? AND version = ?",
                (model_id, version),
            ).fetchone()
            if row is None:
                raise KeyError(f"Model {model_id}@{version} not found in registry.")
            state = json.loads(row["prequential_state_json"])
            state["observations"] = int(state.get("observations", 0)) + new_observations_count
            state["weights_frozen"] = True
            priors = dict(state.get("priors") or {})
            for key, delta in (prior_delta or {}).items():
                priors[key] = int(priors.get(key, 0)) + int(delta)
            state["priors"] = priors
            next_updates = int(row["prequential_updates_count"]) + 1
            conn.execute(
                """
                UPDATE model_registry
                SET prequential_updates_count = ?,
                    prequential_last_refresh_utc = ?,
                    prequential_state_json = ?
                WHERE model_id = ? AND version = ?
                """,
                (
                    next_updates,
                    now_iso,
                    json.dumps(state, ensure_ascii=False, sort_keys=True),
                    model_id,
                    version,
                ),
            )
            conn.commit()
            updated = conn.execute(
                "SELECT * FROM model_registry WHERE model_id = ? AND version = ?",
                (model_id, version),
            ).fetchone()
        return self._row_to_entry(updated)

    def evaluate_and_gate_promotion(
        self,
        model_id: str,
        candidate_version: str,
        metrics: GateEvaluationInput,
        *,
        now_utc: datetime | None = None,
    ) -> ModelPromotionDecision:
        """Run the G0-G8 admission checklist; block promotion on any failure and preserve diagnostic artifacts."""
        now_iso = _iso_utc(_utc_now(now_utc))
        g3_passed = bool(
            _measured(metrics.delta_log_loss)
            and metrics.max_delta_log_loss == GateEvaluationInput.max_delta_log_loss
            and metrics.delta_log_loss <= metrics.max_delta_log_loss
        )
        missing = "Required measured evidence missing or non-finite."
        g4_passed = bool(
            metrics.multiclass_calibration_verified is True
            and _measured(metrics.ece)
            and metrics.max_ece == GateEvaluationInput.max_ece
            and 0.0 <= metrics.ece <= 1.0
            and metrics.ece <= metrics.max_ece
        )
        g5_passed = bool(
            _measured(metrics.coverage) and _measured(metrics.support_series)
            and metrics.min_coverage == GateEvaluationInput.min_coverage
            and metrics.min_support_series == GateEvaluationInput.min_support_series
            and 0.0 <= metrics.coverage <= 1.0
            and metrics.coverage >= metrics.min_coverage
            and isinstance(metrics.support_series, int)
            and not isinstance(metrics.support_series, bool)
            and metrics.support_series >= 0
            and metrics.support_series >= metrics.min_support_series
        )
        g7_passed = bool(
            _measured(metrics.p95_latency_ms)
            and metrics.latency_budget_ms == GateEvaluationInput.latency_budget_ms
            and metrics.p95_latency_ms >= 0.0
            and metrics.p95_latency_ms <= metrics.latency_budget_ms
        )
        checks: list[ModelGateCheck] = [
            ModelGateCheck(
                gate_id="G0",
                name="Provenance & source rights",
                passed=metrics.provenance_verified is True,
                detail="Verified permitted sources and artifact checksums." if metrics.provenance_verified is True else "Source rights or provenance audit incomplete.",
            ),
            ModelGateCheck(
                gate_id="G1",
                name="Target & data validity",
                passed=metrics.target_data_valid is True,
                detail="Target definition, risk sets, and exclusions verified." if metrics.target_data_valid is True else "Target/data validity check failed.",
            ),
            ModelGateCheck(
                gate_id="G2",
                name="Temporal split & leakage invariants",
                passed=metrics.temporal_split_ok is True and metrics.leakage_free is True,
                detail="Block split by complete series and +24h embargo passed." if metrics.temporal_split_ok is True and metrics.leakage_free is True else "Temporal split or leakage invariant failed.",
            ),
            ModelGateCheck(
                gate_id="G3",
                name="Proper scoring utility vs baseline",
                passed=g3_passed,
                detail=missing if not _measured(metrics.delta_log_loss) else f"delta_log_loss={metrics.delta_log_loss:.4f} (registered max {GateEvaluationInput.max_delta_log_loss:.4f}).",
            ),
            ModelGateCheck(
                gate_id="G4",
                name="Calibration & uncertainty",
                passed=g4_passed,
                detail=missing if not _measured(metrics.ece) else f"ECE={metrics.ece:.4f} (valid 0..1, max {GateEvaluationInput.max_ece:.4f}), calibration_verified={metrics.multiclass_calibration_verified}.",
            ),
            ModelGateCheck(
                gate_id="G5",
                name="Minimum coverage & support",
                passed=g5_passed,
                detail=missing if not (_measured(metrics.coverage) and _measured(metrics.support_series)) else f"coverage={metrics.coverage:.2%} (valid 0..1, min {GateEvaluationInput.min_coverage:.2%}), series={metrics.support_series} (min {GateEvaluationInput.min_support_series}).",
            ),
            ModelGateCheck(
                gate_id="G6",
                name="Subgroup guardrails",
                passed=metrics.subgroup_guardrails_passed is True,
                detail="Patch, league, and side subgroup guardrails passed." if metrics.subgroup_guardrails_passed is True else "Subgroup calibration/robustness guardrail failed or unverified.",
            ),
            ModelGateCheck(
                gate_id="G7",
                name="Serving latency budget",
                passed=g7_passed,
                detail=missing if not _measured(metrics.p95_latency_ms) else f"p95_latency_ms={metrics.p95_latency_ms:.2f} (valid >=0, budget <= {GateEvaluationInput.latency_budget_ms:.2f}).",
            ),
            ModelGateCheck(
                gate_id="G8",
                name="Independent review & permissible claim wording",
                passed=metrics.independent_review_completed is True,
                detail="Independent milestone review recorded." if metrics.independent_review_completed is True else "Independent review not completed.",
            ),
        ]
        failed_gates = [check.gate_id for check in checks if not check.passed]
        artifact_id = _new_id("diag")
        decision_id = _new_id("promo")

        with closing(_connect_ops_db(self._db_path)) as conn:
            candidate = conn.execute(
                "SELECT * FROM model_registry WHERE model_id = ? AND version = ?",
                (model_id, candidate_version),
            ).fetchone()
            if candidate is None:
                raise KeyError(f"Candidate {model_id}@{candidate_version} not found in registry.")
            prior_admitted = conn.execute(
                """
                SELECT version FROM model_registry
                WHERE model_id = ? AND target_domain = ? AND patch_domain = ?
                  AND status = 'VALIDATED_FOR_SPECIFIC_USE' AND version != ?
                ORDER BY promoted_at_utc DESC LIMIT 1
                """,
                (model_id, candidate["target_domain"], candidate["patch_domain"], candidate_version),
            ).fetchone()

            if failed_gates:
                resulting_status: ModelLifecycleStatus = "EXPERIMENTAL"
                active_version = str(prior_admitted["version"]) if prior_admitted else None
                fallback_mode: Literal["PRIOR_ADMITTED_VERSION", "DESCRIPTIVE_PLAN_ONLY"] = (
                    "PRIOR_ADMITTED_VERSION" if active_version else "DESCRIPTIVE_PLAN_ONLY"
                )
                serving_admission: Literal["ADMITTED_FOR_DOMAIN", "MODEL_NOT_ADMITTED"] = (
                    "ADMITTED_FOR_DOMAIN" if active_version else "MODEL_NOT_ADMITTED"
                )
                reason = (
                    f"Promotion blocked for {model_id}@{candidate_version}: failed gates {', '.join(failed_gates)}. "
                    + (
                        f"Retaining prior admitted version {active_version}."
                        if active_version
                        else "Serving remains DESCRIPTIVE_PLAN_ONLY (MODEL_NOT_ADMITTED)."
                    )
                )
                conn.execute(
                    """
                    UPDATE model_registry
                    SET status = ?, independent_review_completed = ?, gate_results_json = ?
                    WHERE model_id = ? AND version = ?
                    """,
                    (
                        resulting_status,
                        1 if metrics.independent_review_completed is True else 0,
                        json.dumps([c.model_dump(mode="json") for c in checks], sort_keys=True),
                        model_id,
                        candidate_version,
                    ),
                )
                PatchAnalyzer._insert_alert(
                    conn,
                    code="GATE_REJECTED",
                    severity="WARNING",
                    source_name="model-registry",
                    message=reason,
                    created_at_utc=now_iso,
                    metadata={
                        "model_id": model_id,
                        "candidate_version": candidate_version,
                        "failed_gates": failed_gates,
                        "diagnostic_artifact_id": artifact_id,
                    },
                )
                decision_label: Literal["ADMITTED", "BLOCKED", "ROLLED_BACK"] = "BLOCKED"
            else:
                resulting_status = "VALIDATED_FOR_SPECIFIC_USE"
                active_version = candidate_version
                fallback_mode = "PRIOR_ADMITTED_VERSION"
                serving_admission = "ADMITTED_FOR_DOMAIN"
                reason = (
                    f"Promoted {model_id}@{candidate_version} to VALIDATED_FOR_SPECIFIC_USE "
                    f"for target={candidate['target_domain']} patch={candidate['patch_domain']}; all G0-G8 gates passed."
                )
                if prior_admitted is not None:
                    conn.execute(
                        """
                        UPDATE model_registry
                        SET status = 'RETIRED', retired_at_utc = ?
                        WHERE model_id = ? AND version = ?
                        """,
                        (now_iso, model_id, str(prior_admitted["version"])),
                    )
                conn.execute(
                    """
                    UPDATE model_registry
                    SET status = ?, promoted_at_utc = ?, independent_review_completed = 1, gate_results_json = ?
                    WHERE model_id = ? AND version = ?
                    """,
                    (
                        resulting_status,
                        now_iso,
                        json.dumps([c.model_dump(mode="json") for c in checks], sort_keys=True),
                        model_id,
                        candidate_version,
                    ),
                )
                decision_label = "ADMITTED"

            decision = ModelPromotionDecision(
                decision_id=decision_id,
                model_id=model_id,
                candidate_version=candidate_version,
                decision=decision_label,
                resulting_status=resulting_status,
                active_version=active_version,
                fallback_mode=fallback_mode,
                serving_admission=serving_admission,
                failed_gates=failed_gates,
                gate_results=checks,
                diagnostic_artifact_id=artifact_id,
                decided_at_utc=now_iso,
                reason=reason,
            )
            diagnostic_payload = {
                "artifact_id": artifact_id,
                "model_id": model_id,
                "candidate_version": candidate_version,
                "weights_sha256": candidate["weights_sha256"],
                "failed_gates": failed_gates,
                "metrics": {
                    "delta_log_loss": _safe_metric_float(metrics.delta_log_loss),
                    "ece": _safe_metric_float(metrics.ece),
                    "coverage": _safe_metric_float(metrics.coverage),
                    "support_series": _safe_metric_float(metrics.support_series),
                    "p95_latency_ms": _safe_metric_float(metrics.p95_latency_ms),
                },
                "notes": metrics.diagnostic_notes,
            }
            conn.execute(
                """
                INSERT INTO model_promotion_decisions (
                    decision_id, model_id, candidate_version, decision, resulting_status,
                    active_version, fallback_mode, serving_admission, failed_gates_json,
                    gate_results_json, diagnostic_artifact_id, diagnostic_payload_json,
                    decided_at_utc, reason
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    decision.decision_id,
                    decision.model_id,
                    decision.candidate_version,
                    decision.decision,
                    decision.resulting_status,
                    decision.active_version,
                    decision.fallback_mode,
                    decision.serving_admission,
                    json.dumps(decision.failed_gates),
                    json.dumps([c.model_dump(mode="json") for c in checks], sort_keys=True),
                    decision.diagnostic_artifact_id,
                    json.dumps(diagnostic_payload, ensure_ascii=False, sort_keys=True, allow_nan=False),
                    decision.decided_at_utc,
                    decision.reason,
                ),
            )
            conn.commit()
        return decision

    def rollback_model(
        self,
        model_id: str,
        *,
        target_version: str | None = None,
        reason: str = "Operator rollback requested.",
        now_utc: datetime | None = None,
    ) -> ModelPromotionDecision:
        """Deterministically retire active model(s) and revert to a previously admitted RETIRED version or DESCRIPTIVE_PLAN_ONLY."""
        now_iso = _iso_utc(_utc_now(now_utc))
        decision_id = _new_id("rollback")
        artifact_id = _new_id("diag")

        with closing(_connect_ops_db(self._db_path)) as conn:
            # Validate target_version BEFORE mutating any active rows.
            if target_version is not None:
                target_row = conn.execute(
                    "SELECT * FROM model_registry WHERE model_id = ? AND version = ?",
                    (model_id, target_version),
                ).fetchone()
                if target_row is None:
                    raise KeyError(f"Rollback target {model_id}@{target_version} not found.")
                if target_row["status"] != "RETIRED":
                    raise ValueError(
                        f"Cannot roll back to {model_id}@{target_version} with status {target_row['status']}; "
                        "rollback target must be a previously admitted RETIRED version."
                    )
                if target_row["promoted_at_utc"] is None:
                    raise ValueError(
                        f"Cannot roll back to unadmitted version {model_id}@{target_version}; use descriptive fallback."
                    )
                try:
                    raw_gates = json.loads(target_row["gate_results_json"] or "[]")
                except (TypeError, ValueError) as exc:
                    raise ValueError(
                        f"Rollback target {model_id}@{target_version} has invalid gate_results_json."
                    ) from exc
                passed_gates = {
                    str(g.get("gate_id"))
                    for g in raw_gates
                    if isinstance(g, dict) and g.get("passed") is True
                }
                if not _ALL_REQUIRED_GATES.issubset(passed_gates):
                    raise ValueError(
                        f"Cannot roll back to {model_id}@{target_version}: missing passing G0-G8 gate evidence."
                    )

            active_rows = conn.execute(
                """
                SELECT * FROM model_registry
                WHERE model_id = ? AND status = 'VALIDATED_FOR_SPECIFIC_USE'
                ORDER BY promoted_at_utc DESC
                """,
                (model_id,),
            ).fetchall()
            retired_version = str(active_rows[0]["version"]) if active_rows else "none"
            if active_rows:
                conn.execute(
                    "UPDATE model_registry SET status = 'RETIRED', retired_at_utc = ? WHERE model_id = ? AND status = 'VALIDATED_FOR_SPECIFIC_USE'",
                    (now_iso, model_id),
                )

            active_version: str | None = None
            resulting_status: ModelLifecycleStatus = "RETIRED"
            fallback_mode: Literal["PRIOR_ADMITTED_VERSION", "DESCRIPTIVE_PLAN_ONLY"] = "DESCRIPTIVE_PLAN_ONLY"
            serving_admission: Literal["ADMITTED_FOR_DOMAIN", "MODEL_NOT_ADMITTED"] = "MODEL_NOT_ADMITTED"

            if target_version is not None:
                conn.execute(
                    """
                    UPDATE model_registry
                    SET status = 'VALIDATED_FOR_SPECIFIC_USE', retired_at_utc = NULL
                    WHERE model_id = ? AND version = ?
                    """,
                    (model_id, target_version),
                )
                active_version = target_version
                resulting_status = "VALIDATED_FOR_SPECIFIC_USE"
                fallback_mode = "PRIOR_ADMITTED_VERSION"
                serving_admission = "ADMITTED_FOR_DOMAIN"

            decision = ModelPromotionDecision(
                decision_id=decision_id,
                model_id=model_id,
                candidate_version=retired_version,
                decision="ROLLED_BACK",
                resulting_status=resulting_status,
                active_version=active_version,
                fallback_mode=fallback_mode,
                serving_admission=serving_admission,
                failed_gates=[],
                gate_results=[],
                diagnostic_artifact_id=artifact_id,
                decided_at_utc=now_iso,
                reason=(
                    f"Rolled back {model_id} from {retired_version} to {active_version}. {reason}"
                    if active_version
                    else f"Rolled back {model_id} ({retired_version}) to DESCRIPTIVE_PLAN_ONLY (MODEL_NOT_ADMITTED). {reason}"
                ),
            )
            conn.execute(
                """
                INSERT INTO model_promotion_decisions (
                    decision_id, model_id, candidate_version, decision, resulting_status,
                    active_version, fallback_mode, serving_admission, failed_gates_json,
                    gate_results_json, diagnostic_artifact_id, diagnostic_payload_json,
                    decided_at_utc, reason
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, '[]', '[]', ?, ?, ?, ?)
                """,
                (
                    decision.decision_id,
                    decision.model_id,
                    decision.candidate_version,
                    decision.decision,
                    decision.resulting_status,
                    decision.active_version,
                    decision.fallback_mode,
                    decision.serving_admission,
                    decision.diagnostic_artifact_id,
                    json.dumps({"retired_version": retired_version, "restored_version": active_version, "reason": reason}),
                    decision.decided_at_utc,
                    decision.reason,
                ),
            )
            conn.commit()
        return decision

    def record_calculation_snapshot(
        self,
        *,
        model_id: str,
        model_version: str,
        context_hash: str,
        output: dict[str, Any],
        now_utc: datetime | None = None,
    ) -> str:
        snapshot_id = _new_id("calc")
        with closing(_connect_ops_db(self._db_path)) as conn:
            conn.execute(
                """
                INSERT INTO calculation_snapshots (snapshot_id, model_id, model_version, context_hash, created_at_utc, output_json)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    snapshot_id,
                    model_id,
                    model_version,
                    context_hash,
                    _iso_utc(_utc_now(now_utc)),
                    json.dumps(output, ensure_ascii=False, sort_keys=True),
                ),
            )
            conn.commit()
        return snapshot_id

    def read_calculation_snapshot(self, snapshot_id: str) -> dict[str, Any] | None:
        with closing(_connect_ops_db(self._db_path)) as conn:
            row = conn.execute(
                "SELECT * FROM calculation_snapshots WHERE snapshot_id = ?",
                (snapshot_id,),
            ).fetchone()
        if row is None:
            return None
        return {
            "snapshot_id": row["snapshot_id"],
            "model_id": row["model_id"],
            "model_version": row["model_version"],
            "context_hash": row["context_hash"],
            "created_at_utc": row["created_at_utc"],
            "output": json.loads(row["output_json"]),
        }

    def list_models(self) -> list[ModelRegistryEntry]:
        if self._read_only and not self._db_path.is_file():
            return []
        conn_ctx = _connect_ops_db_ro(self._db_path) if self._read_only else _connect_ops_db(self._db_path)
        with closing(conn_ctx) as conn:
            rows = conn.execute(
                "SELECT * FROM model_registry ORDER BY model_id ASC, registered_at_utc ASC"
            ).fetchall()
        return [self._row_to_entry(row) for row in rows]

    def list_promotion_decisions(self, model_id: str | None = None) -> list[dict[str, Any]]:
        if self._read_only and not self._db_path.is_file():
            return []
        connector = _connect_ops_db_ro if self._read_only else _connect_ops_db
        with closing(connector(self._db_path)) as conn:
            if model_id is None:
                rows = conn.execute("SELECT * FROM model_promotion_decisions ORDER BY decided_at_utc ASC").fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM model_promotion_decisions WHERE model_id = ? ORDER BY decided_at_utc ASC",
                    (model_id,),
                ).fetchall()
        return [
            {
                "decision_id": r["decision_id"],
                "model_id": r["model_id"],
                "candidate_version": r["candidate_version"],
                "decision": r["decision"],
                "resulting_status": r["resulting_status"],
                "active_version": r["active_version"],
                "fallback_mode": r["fallback_mode"],
                "serving_admission": r["serving_admission"],
                "failed_gates": json.loads(r["failed_gates_json"]),
                "gate_results": json.loads(r["gate_results_json"]),
                "diagnostic_artifact_id": r["diagnostic_artifact_id"],
                "diagnostic_payload": json.loads(r["diagnostic_payload_json"]),
                "decided_at_utc": r["decided_at_utc"],
                "reason": r["reason"],
            }
            for r in rows
        ]

    @staticmethod
    def _row_to_entry(row: sqlite3.Row) -> ModelRegistryEntry:
        return ModelRegistryEntry(
            model_id=row["model_id"],
            version=row["version"],
            target_domain=row["target_domain"],
            patch_domain=row["patch_domain"],
            status=row["status"],
            weights_sha256=row["weights_sha256"],
            dataset_version=row["dataset_version"],
            feature_version=row["feature_version"],
            as_of_cutoff_utc=row["as_of_cutoff_utc"],
            registered_at_utc=row["registered_at_utc"],
            promoted_at_utc=row["promoted_at_utc"],
            retired_at_utc=row["retired_at_utc"],
            prequential_updates_count=int(row["prequential_updates_count"]),
            prequential_last_refresh_utc=row["prequential_last_refresh_utc"],
            frozen_parameters=bool(row["frozen_parameters"]),
            independent_review_completed=bool(row["independent_review_completed"]),
            gate_results=json.loads(row["gate_results_json"]),
        )


def _intake_freshness(
    conn: sqlite3.Connection, source: str, now: datetime, threshold: int, *, unavailable: bool = False,
) -> tuple[FeedHealthState, str | None, int | None]:
    """Last distinct accepted input, not poll time, publication time or release eligibility."""
    result = conn.execute(
        """SELECT acquired_at_utc FROM intake_records
           WHERE source_name = ? AND admission_status = 'ADMITTED' ORDER BY id DESC LIMIT 1""",
        (source,),
    ).fetchone()
    if result is None:
        return "NO_DATA", None, None
    accepted = str(result["acquired_at_utc"])
    age = (now - _parse_iso(accepted)).total_seconds()
    if age < 0:
        return "DEGRADED", accepted, None  # Clock skew must not pass as fresh data.
    status: FeedHealthState = "NO_DATA" if unavailable else "STALE" if age > threshold else "HEALTHY"
    return status, accepted, int(age)


class OpsRunner:
    """Persistent operational runner orchestrating intake, patch analysis, model registry, and health reporting."""

    def __init__(
        self,
        state_dir: Path | str,
        *,
        mode: Literal["SYNTHETIC", "CONFIGURED"] = "SYNTHETIC",
        stale_threshold_seconds: int = DEFAULT_STALE_THRESHOLD_SECONDS,
        read_only: bool = False,
    ) -> None:
        self._state_dir = Path(state_dir).resolve()
        self._db_path = self._state_dir / OPS_DB_FILENAME
        self._mode: Literal["SYNTHETIC", "CONFIGURED"] = mode
        self._stale_threshold_seconds = stale_threshold_seconds
        self._read_only = read_only
        if not self._read_only:
            with closing(_connect_ops_db(self._db_path)) as conn:
                conn.execute(
                    "INSERT OR REPLACE INTO ops_metadata (key, value) VALUES ('mode', ?)",
                    (mode,),
                )
                conn.execute(
                    "INSERT OR REPLACE INTO ops_metadata (key, value) VALUES ('stale_threshold_seconds', ?)",
                    (str(stale_threshold_seconds),),
                )
                conn.commit()
        self.patch_analyzer = PatchAnalyzer(self._db_path, read_only=read_only)
        self.model_registry = ModelRegistryService(self._db_path, read_only=read_only)

    @property
    def db_path(self) -> Path:
        return self._db_path

    def poll_adapter(
        self,
        adapter: IntakeSourceAdapter,
        *,
        now_utc: datetime | None = None,
        max_retries: int = 2,
        sleep_fn: Callable[[float], None] | None = None,
    ) -> dict[str, Any]:
        """Idempotently poll an adapter from its persisted cursor with retry/backoff and quarantine."""
        now = _utc_now(now_utc)
        now_iso = _iso_utc(now)
        sleeper = sleep_fn or time.sleep

        with closing(_connect_ops_db(self._db_path)) as conn:
            row = conn.execute(
                "SELECT cursor, duplicate_skipped_count FROM feed_cursors WHERE source_name = ?",
                (adapter.source_name,),
            ).fetchone()
            cursor: str | None = str(row["cursor"]) if (row is not None and row["cursor"] is not None) else None
            conn.execute(
                """
                INSERT INTO feed_cursors (source_name, feed_kind, cursor, last_poll_at_utc, entitlement_status)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(source_name) DO UPDATE SET
                    feed_kind=excluded.feed_kind,
                    last_poll_at_utc=excluded.last_poll_at_utc,
                    entitlement_status=excluded.entitlement_status
                """,
                (adapter.source_name, adapter.feed_kind, cursor, now_iso, adapter.entitlement_status),
            )
            conn.commit()

        alerts: list[OpsAlert] = []
        retries = 0
        batch: IntakeBatch | None = None
        last_error_code: str | None = None

        for attempt in range(max_retries + 1):
            try:
                batch = adapter.fetch_since(cursor, now_utc=now)
                last_error_code = None
                break
            except IntakeFetchError as exc:
                last_error_code = exc.code
                if exc.code == "AUTH_EXPIRED_401":
                    with closing(_connect_ops_db(self._db_path)) as conn:
                        conn.execute(
                            "UPDATE feed_cursors SET last_error_code = ? WHERE source_name = ?",
                            (exc.code, adapter.source_name),
                        )
                        alerts.append(
                            PatchAnalyzer._insert_alert(
                                conn,
                                code="AUTH_EXPIRED_401",
                                severity="CRITICAL",
                                source_name=adapter.source_name,
                                message=exc.message,
                                created_at_utc=now_iso,
                                metadata={"attempt": attempt + 1},
                            )
                        )
                        conn.commit()
                    return {
                        "source_name": adapter.source_name,
                        "status": "AUTH_BLOCKED",
                        "admitted": 0,
                        "duplicates_skipped": 0,
                        "quarantined": 0,
                        "retries": retries,
                        "alerts": alerts,
                        "error_code": exc.code,
                    }
                if exc.code == "RATE_LIMITED_429":
                    with closing(_connect_ops_db(self._db_path)) as conn:
                        conn.execute(
                            "UPDATE feed_cursors SET last_error_code = ? WHERE source_name = ?",
                            (exc.code, adapter.source_name),
                        )
                        alerts.append(
                            PatchAnalyzer._insert_alert(
                                conn,
                                code="RATE_LIMITED_429",
                                severity="WARNING",
                                source_name=adapter.source_name,
                                message=f"Rate limit 429 on {adapter.source_name}; backing off before retry.",
                                created_at_utc=now_iso,
                                metadata={
                                    "attempt": attempt + 1,
                                    "retry_after_seconds": exc.retry_after_seconds or (2.0 ** attempt),
                                },
                            )
                        )
                        conn.commit()
                    if attempt < max_retries:
                        retries += 1
                        sleeper(min(exc.retry_after_seconds or (2.0 ** attempt), 60.0))
                        continue
                elif exc.code == "NETWORK_DROP":
                    with closing(_connect_ops_db(self._db_path)) as conn:
                        conn.execute(
                            "UPDATE feed_cursors SET last_error_code = ? WHERE source_name = ?",
                            (exc.code, adapter.source_name),
                        )
                        alerts.append(
                            PatchAnalyzer._insert_alert(
                                conn,
                                code="NETWORK_DROP",
                                severity="ERROR",
                                source_name=adapter.source_name,
                                message=f"Connection dropped while polling {adapter.source_name}: {exc.message}",
                                created_at_utc=now_iso,
                                metadata={"attempt": attempt + 1},
                            )
                        )
                        conn.commit()
                    if attempt < max_retries:
                        retries += 1
                        sleeper(min(0.5 * (attempt + 1), 5.0))
                        continue
                else:
                    with closing(_connect_ops_db(self._db_path)) as conn:
                        conn.execute(
                            "UPDATE feed_cursors SET last_error_code = ? WHERE source_name = ?",
                            (exc.code, adapter.source_name),
                        )
                        conn.commit()
                    break

        if batch is None:
            return {
                "source_name": adapter.source_name,
                "status": "DEGRADED",
                "admitted": 0,
                "duplicates_skipped": 0,
                "quarantined": 0,
                "retries": retries,
                "alerts": alerts,
                "error_code": last_error_code,
            }

        admitted = 0
        duplicates = 0
        quarantined = 0

        with closing(_connect_ops_db(self._db_path)) as conn:
            conn.execute("BEGIN IMMEDIATE")
            for record in batch.records:
                validation_error = _validate_record(record)
                digest = record.payload_sha256 or _canonical_sha256(record.payload)
                series_key = record.series_id if record.series_id else f"invalid-{digest[7:19]}"
                rev_key = record.revision_id if record.revision_id else "invalid"

                existing = conn.execute(
                    """
                    SELECT id FROM intake_records
                    WHERE source_name = ? AND series_id = ? AND revision_id = ? AND payload_sha256 = ?
                    """,
                    (adapter.source_name, series_key, rev_key, digest),
                ).fetchone()
                if existing is not None:
                    duplicates += 1
                    continue

                if validation_error is not None:
                    admission_status: AdmissionStatus = "QUARANTINED"
                    avail_utc = now_iso
                    quarantined += 1
                    alerts.append(
                        PatchAnalyzer._insert_alert(
                            conn,
                            code="QUARANTINED_INPUT",
                            severity="WARNING",
                            source_name=adapter.source_name,
                            message=f"Quarantined record {series_key}@{rev_key}: {validation_error}.",
                            created_at_utc=now_iso,
                            metadata={
                                "series_id": series_key,
                                "revision_id": rev_key,
                                "reason": validation_error,
                                "payload_sha256": digest,
                            },
                        )
                    )
                else:
                    admission_status = "ADMITTED"
                    if record.availability_time_utc is not None:
                        avail_utc = _iso_utc(_parse_iso(record.availability_time_utc))
                    else:
                        avail_utc = _iso_utc(_parse_iso(record.published_at_utc) + timedelta(hours=DEFAULT_EMBARGO_HOURS))
                    admitted += 1

                meta = {
                    "published_at_utc": record.published_at_utc,
                    "authorized": record.authorized,
                    "is_partial": record.is_partial,
                    "payload_keys": sorted(record.payload.keys()) if isinstance(record.payload, dict) else [],
                }
                conn.execute(
                    """
                    INSERT INTO intake_records (
                        source_name, series_id, revision_id, payload_sha256,
                        acquired_at_utc, availability_time_utc, admission_status,
                        quarantine_reason, declared_patch, tournament_scope, metadata_json
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        adapter.source_name,
                        series_key,
                        rev_key,
                        digest,
                        now_iso,
                        avail_utc,
                        admission_status,
                        validation_error,
                        record.declared_patch,
                        record.tournament_scope,
                        json.dumps(meta, ensure_ascii=False, sort_keys=True),
                    ),
                )

            conn.execute(
                """
                UPDATE feed_cursors
                SET cursor = ?,
                    last_success_at_utc = ?,
                    last_error_code = ?,
                    entitlement_status = ?,
                    duplicate_skipped_count = duplicate_skipped_count + ?
                WHERE source_name = ?
                """,
                (
                    batch.next_cursor,
                    now_iso,
                    "NO_DATA" if batch.data_unavailable else None,
                    batch.entitlement_status,
                    duplicates,
                    adapter.source_name,
                ),
            )
            status, _, _ = _intake_freshness(
                conn, adapter.source_name, now, self._stale_threshold_seconds, unavailable=batch.data_unavailable,
            )
            conn.execute(
                """
                UPDATE ops_alerts
                SET resolved = 1
                WHERE source_name = ? AND resolved = 0
                  AND (code IN ('NETWORK_DROP', 'AUTH_EXPIRED_401', 'RATE_LIMITED_429')
                       OR (code = 'STALE_STATE' AND ? = 'HEALTHY'))
                """,
                (adapter.source_name, status),
            )
            conn.commit()

        return {
            "source_name": adapter.source_name,
            "status": status,
            "admitted": admitted,
            "duplicates_skipped": duplicates,
            "quarantined": quarantined,
            "retries": retries,
            "alerts": alerts,
            "error_code": None,
        }

    def check_stale_state(
        self,
        *,
        now_utc: datetime | None = None,
        stale_threshold_seconds: int | None = None,
    ) -> list[OpsAlert]:
        now = _utc_now(now_utc)
        now_iso = _iso_utc(now)
        threshold = stale_threshold_seconds if stale_threshold_seconds is not None else self._stale_threshold_seconds
        emitted: list[OpsAlert] = []
        with closing(_connect_ops_db(self._db_path)) as conn:
            conn.execute("BEGIN IMMEDIATE")
            rows = conn.execute(
                "SELECT source_name, last_error_code FROM feed_cursors WHERE last_success_at_utc IS NOT NULL"
            ).fetchall()
            for row in rows:
                source = str(row["source_name"])
                status, _, age = _intake_freshness(
                    conn, source, now, threshold, unavailable=row["last_error_code"] == "NO_DATA",
                )
                if status not in ("STALE", "NO_DATA") or conn.execute(
                    "SELECT 1 FROM ops_alerts WHERE source_name = ? AND code = 'STALE_STATE' AND resolved = 0",
                    (source,),
                ).fetchone():
                    continue
                message = (
                    f"Feed {source} has no available snapshot or accepted records."
                    if status == "NO_DATA" else
                    f"Feed {source} last accepted new data {age}s ago (threshold {threshold}s)."
                )
                emitted.append(PatchAnalyzer._insert_alert(
                    conn, code="STALE_STATE", severity="WARNING", source_name=source, message=message,
                    created_at_utc=now_iso,
                    metadata={"age_seconds": age, "threshold_seconds": threshold, "reason": status},
                ))
            conn.commit()
        return emitted

    def run_cycle(
        self,
        adapters: Sequence[IntakeSourceAdapter],
        *,
        now_utc: datetime | None = None,
        max_retries: int = 2,
        sleep_fn: Callable[[float], None] | None = None,
        prequential_models: Sequence[tuple[str, str]] | None = None,
    ) -> OpsCycleSummary:
        started = _utc_now(now_utc)
        total_admitted = 0
        total_duplicates = 0
        total_quarantined = 0
        total_retries = 0
        alerts: list[OpsAlert] = []

        for adapter in adapters:
            result = self.poll_adapter(adapter, now_utc=started, max_retries=max_retries, sleep_fn=sleep_fn)
            total_admitted += int(result["admitted"])
            total_duplicates += int(result["duplicates_skipped"])
            total_quarantined += int(result["quarantined"])
            total_retries += int(result["retries"])
            alerts.extend(result["alerts"])

        prequential_refreshes = 0
        if total_admitted > 0 and prequential_models:
            for model_id, version in prequential_models:
                self.model_registry.refresh_prequential_state(
                    model_id,
                    version,
                    new_observations_count=total_admitted,
                    now_utc=started,
                )
                prequential_refreshes += 1

        completed = _utc_now(now_utc)
        return OpsCycleSummary(
            cycle_id=_new_id("cycle"),
            started_at_utc=_iso_utc(started),
            completed_at_utc=_iso_utc(completed),
            mode=self._mode,
            polls_attempted=len(adapters),
            new_records_admitted=total_admitted,
            duplicates_skipped=total_duplicates,
            quarantined_records=total_quarantined,
            retries_performed=total_retries,
            alerts_emitted=alerts,
            patch_sync=self.patch_analyzer.sync_status(now_utc=completed),
            prequential_refreshes=prequential_refreshes,
        )

    def count_records(self, *, admission_status: AdmissionStatus | None = None) -> int:
        with closing(_connect_ops_db(self._db_path)) as conn:
            if admission_status is None:
                row = conn.execute("SELECT COUNT(*) AS c FROM intake_records").fetchone()
            else:
                row = conn.execute(
                    "SELECT COUNT(*) AS c FROM intake_records WHERE admission_status = ?",
                    (admission_status,),
                ).fetchone()
        return int(row["c"]) if row else 0

    def list_intake_records(self) -> list[dict[str, Any]]:
        with closing(_connect_ops_db(self._db_path)) as conn:
            rows = conn.execute("SELECT * FROM intake_records ORDER BY id ASC").fetchall()
        return [
            {
                "source_name": r["source_name"],
                "series_id": r["series_id"],
                "revision_id": r["revision_id"],
                "payload_sha256": r["payload_sha256"],
                "acquired_at_utc": r["acquired_at_utc"],
                "availability_time_utc": r["availability_time_utc"],
                "admission_status": r["admission_status"],
                "quarantine_reason": r["quarantine_reason"],
                "declared_patch": r["declared_patch"],
                "tournament_scope": r["tournament_scope"],
                "metadata": json.loads(r["metadata_json"]),
            }
            for r in rows
        ]

    @staticmethod
    def _discarded_row(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "game_id": row["game_id"],
            "source_name": row["source_name"],
            "reason": row["reason"],
            "attempts": int(row["attempts"]),
            "max_attempts": int(row["max_attempts"]),
            "first_failed_at_utc": row["first_failed_at_utc"],
            "last_failed_at_utc": row["last_failed_at_utc"],
            "next_retry_at_utc": row["next_retry_at_utc"],
            "status": row["status"],
        }

    def record_discarded_game(
        self,
        game_id: str,
        source_name: str,
        reason: str,
        *,
        now_utc: datetime | None = None,
        backoff_days: int = 7,
        max_attempts: int = 4,
    ) -> dict[str, Any]:
        if self._read_only:
            raise PermissionError("Read-only ops store")
        if not game_id or not game_id.strip():
            raise ValueError("game_id is required.")
        if not source_name or not source_name.strip():
            raise ValueError("source_name is required.")
        if not reason or not reason.strip():
            raise ValueError("reason is required.")
        if backoff_days < 1 or max_attempts < 1:
            raise ValueError("backoff_days and max_attempts must be >= 1.")
        now = _utc_now(now_utc)
        now_iso = _iso_utc(now)
        gid = game_id.strip()
        src = source_name.strip()
        why = reason.strip()

        with closing(_connect_ops_db(self._db_path)) as conn:
            conn.execute("BEGIN IMMEDIATE")
            existing = conn.execute(
                "SELECT * FROM ops_discarded_games WHERE game_id = ?",
                (gid,),
            ).fetchone()
            if existing is None or existing["status"] == "RECOVERED":
                attempts = 1
                first_failed = now_iso
            else:
                attempts = int(existing["attempts"]) + 1
                first_failed = str(existing["first_failed_at_utc"])
            if attempts >= max_attempts:
                status = "EXHAUSTED"
                next_retry: str | None = None
            else:
                status = "PENDING_RETRY"
                next_retry = _iso_utc(now + timedelta(days=backoff_days))
            conn.execute(
                """
                INSERT INTO ops_discarded_games (
                    game_id, source_name, reason, attempts, max_attempts,
                    first_failed_at_utc, last_failed_at_utc, next_retry_at_utc, status
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(game_id) DO UPDATE SET
                    source_name=excluded.source_name,
                    reason=excluded.reason,
                    attempts=excluded.attempts,
                    max_attempts=excluded.max_attempts,
                    first_failed_at_utc=excluded.first_failed_at_utc,
                    last_failed_at_utc=excluded.last_failed_at_utc,
                    next_retry_at_utc=excluded.next_retry_at_utc,
                    status=excluded.status
                """,
                (gid, src, why, attempts, max_attempts, first_failed, now_iso, next_retry, status),
            )
            saved = conn.execute("SELECT * FROM ops_discarded_games WHERE game_id = ?", (gid,)).fetchone()
            conn.commit()
        return self._discarded_row(saved)

    def list_due_discarded_games(
        self,
        *,
        now_utc: datetime | None = None,
        source_name: str | None = None,
    ) -> list[dict[str, Any]]:
        if self._read_only and not self._db_path.is_file():
            return []
        now = _utc_now(now_utc)
        connector = _connect_ops_db_ro if self._read_only else _connect_ops_db
        with closing(connector(self._db_path)) as conn:
            if not conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='ops_discarded_games'"
            ).fetchone():
                return []
            if source_name is None:
                rows = conn.execute(
                    "SELECT * FROM ops_discarded_games WHERE status = 'PENDING_RETRY' AND next_retry_at_utc IS NOT NULL"
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM ops_discarded_games WHERE status = 'PENDING_RETRY' "
                    "AND next_retry_at_utc IS NOT NULL AND source_name = ?",
                    (source_name,),
                ).fetchall()
        due = [
            self._discarded_row(r)
            for r in rows
            if _parse_iso(str(r["next_retry_at_utc"])) <= now
        ]
        due.sort(key=lambda item: (item["next_retry_at_utc"] or "", item["game_id"]))
        return due

    def mark_discarded_game_recovered(
        self,
        game_id: str,
        *,
        now_utc: datetime | None = None,
    ) -> dict[str, Any] | None:
        if self._read_only:
            raise PermissionError("Read-only ops store")
        gid = game_id.strip()
        with closing(_connect_ops_db(self._db_path)) as conn:
            conn.execute("BEGIN IMMEDIATE")
            existing = conn.execute(
                "SELECT * FROM ops_discarded_games WHERE game_id = ?",
                (gid,),
            ).fetchone()
            if existing is None:
                conn.rollback()
                return None
            conn.execute(
                "UPDATE ops_discarded_games SET status = 'RECOVERED', next_retry_at_utc = NULL WHERE game_id = ?",
                (gid,),
            )
            updated = conn.execute("SELECT * FROM ops_discarded_games WHERE game_id = ?", (gid,)).fetchone()
            conn.commit()
        return self._discarded_row(updated)

    @staticmethod
    def _query_discarded_summary(conn: sqlite3.Connection) -> DiscardedGamesSummary:
        if not conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='ops_discarded_games'"
        ).fetchone():
            return DiscardedGamesSummary()
        counts = dict(
            conn.execute("SELECT status, COUNT(*) FROM ops_discarded_games GROUP BY status").fetchall()
        )
        return DiscardedGamesSummary(
            pending_retry=int(counts.get("PENDING_RETRY", 0)),
            exhausted=int(counts.get("EXHAUSTED", 0)),
            recovered=int(counts.get("RECOVERED", 0)),
        )

    def discarded_games_summary(self) -> DiscardedGamesSummary:
        if self._read_only and not self._db_path.is_file():
            return DiscardedGamesSummary()
        connector = _connect_ops_db_ro if self._read_only else _connect_ops_db
        with closing(connector(self._db_path)) as conn:
            return self._query_discarded_summary(conn)

    def build_health_response(self, *, now_utc: datetime | None = None) -> OpsHealthResponse:
        now = _utc_now(now_utc)
        now_iso = _iso_utc(now)
        if self._read_only and not self._db_path.is_file():
            return default_unconfigured_ops_health(now_utc=now)
        conn_ctx = _connect_ops_db_ro(self._db_path) if self._read_only else _connect_ops_db(self._db_path)
        with closing(conn_ctx) as conn:
            # Read counters and their accepted-intake clock from one SQLite snapshot.
            conn.execute("BEGIN")
            mode_row = conn.execute("SELECT value FROM ops_metadata WHERE key = 'mode'").fetchone()
            mode: Literal["SYNTHETIC", "CONFIGURED", "UNCONFIGURED"] = (
                str(mode_row["value"]) if mode_row and mode_row["value"] in ("SYNTHETIC", "CONFIGURED") else self._mode
            )
            threshold_row = conn.execute(
                "SELECT value FROM ops_metadata WHERE key = 'stale_threshold_seconds'"
            ).fetchone()
            threshold = int(threshold_row["value"]) if threshold_row else self._stale_threshold_seconds
            feed_rows = conn.execute("SELECT * FROM feed_cursors ORDER BY source_name ASC").fetchall()
            alert_rows = conn.execute(
                "SELECT * FROM ops_alerts WHERE resolved = 0 ORDER BY created_at_utc DESC LIMIT 50"
            ).fetchall()
            discarded_summary = self._query_discarded_summary(conn)

            feeds: list[OpsFeedStatus] = []
            for row in feed_rows:
                counts = conn.execute(
                    """
                    SELECT
                        SUM(CASE WHEN admission_status = 'ADMITTED' THEN 1 ELSE 0 END) AS admitted_cnt,
                        SUM(CASE WHEN admission_status = 'QUARANTINED' THEN 1 ELSE 0 END) AS quarantined_cnt
                    FROM intake_records WHERE source_name = ?
                    """,
                    (row["source_name"],),
                ).fetchone()
                last_ok = row["last_success_at_utc"]
                err = row["last_error_code"]
                f_status, last_accepted, age = _intake_freshness(
                    conn, row["source_name"], now, threshold, unavailable=err == "NO_DATA",
                )
                if err == "AUTH_EXPIRED_401":
                    f_status = "AUTH_BLOCKED"
                elif err is not None and err != "NO_DATA":
                    f_status = "DEGRADED"
                elif last_ok is None:
                    f_status = "UNCONFIGURED"
                feeds.append(
                    OpsFeedStatus(
                        source_name=row["source_name"],
                        feed_kind=row["feed_kind"],
                        status=f_status,
                        cursor=row["cursor"],
                        last_poll_at_utc=row["last_poll_at_utc"],
                        last_success_at_utc=last_ok,
                        last_accepted_at_utc=last_accepted,
                        freshness_age_seconds=age,
                        admitted_count=int(counts["admitted_cnt"] or 0),
                        quarantined_count=int(counts["quarantined_cnt"] or 0),
                        duplicate_skipped_count=int(row["duplicate_skipped_count"] or 0),
                        last_error_code=err,
                        entitlement_status=row["entitlement_status"],
                    )
                )

        active_alerts = [
            OpsAlert(
                alert_id=r["alert_id"],
                code=r["code"],
                severity=r["severity"],
                source_name=r["source_name"],
                message=r["message"],
                created_at_utc=r["created_at_utc"],
                resolved=bool(r["resolved"]),
                metadata=json.loads(r["metadata_json"]),
            )
            for r in alert_rows
        ]
        models = self.model_registry.list_models()
        patch_sync = self.patch_analyzer.sync_status(now_utc=now)
        any_admitted = any(m.status == "VALIDATED_FOR_SPECIFIC_USE" for m in models)
        degraded = any(f.status != "HEALTHY" for f in feeds) or any(
            a.severity in ("ERROR", "CRITICAL") for a in active_alerts
        )
        overall_status: Literal["HEALTHY", "DEGRADED", "UNCONFIGURED"]
        if not feeds and not models and patch_sync.latest_ddragon_build is None:
            overall_status = "UNCONFIGURED"
        elif degraded:
            overall_status = "DEGRADED"
        else:
            overall_status = "HEALTHY"

        entitlement: Literal["HTTP_403_UNPROVISIONED", "SYNTHETIC_LOCAL", "PROVISIONED"] = (
            "SYNTHETIC_LOCAL" if mode == "SYNTHETIC" else "HTTP_403_UNPROVISIONED"
        )
        return OpsHealthResponse(
            schema_version="1.0",
            status=overall_status,
            mode=mode,
            generated_at_utc=now_iso,
            unattended_24h_soak_status="PENDING_DEPLOYMENT",
            file_download_entitlement_status=entitlement,
            feeds=feeds,
            patch_sync=patch_sync,
            models=models,
            active_alerts=active_alerts,
            active_regime=self.patch_analyzer.get_active_regime(),
            discarded_games=discarded_summary,
            serving_admission_summary="PARTIALLY_ADMITTED" if any_admitted else "MODEL_NOT_ADMITTED",
            scrim_admission_status="SCRIM_FEED_NOT_PROVISIONED",
            m08_serving_admission="M08_MODEL_NOT_ADMITTED",
            notes=[
                "Read-only operational health projection; credentials and local filesystem paths are never disclosed.",
                "Last success is a poll heartbeat. Freshness measures new accepted intake, not event recency or release eligibility.",
                "24-hour unattended production soak remains PENDING_DEPLOYMENT until configured on a persistent host.",
            ],
        )


def default_unconfigured_ops_health(*, now_utc: datetime | None = None) -> OpsHealthResponse:
    """Truthful read-only default returned when --ops-state-dir / RIFT_OPS_STATE_DIR is not configured."""
    now_iso = _iso_utc(_utc_now(now_utc))
    return OpsHealthResponse(
        schema_version="1.0",
        status="UNCONFIGURED",
        mode="UNCONFIGURED",
        generated_at_utc=now_iso,
        unattended_24h_soak_status="PENDING_DEPLOYMENT",
        file_download_entitlement_status="HTTP_403_UNPROVISIONED",
        feeds=[],
        patch_sync=PatchSyncStatus(),
        models=[],
        active_alerts=[],
        serving_admission_summary="MODEL_NOT_ADMITTED",
        scrim_admission_status="SCRIM_FEED_NOT_PROVISIONED",
        m08_serving_admission="M08_MODEL_NOT_ADMITTED",
        notes=[
            "No operational state directory configured (--ops-state-dir or RIFT_OPS_STATE_DIR). Start scripts/ops_daemon.py to populate persisted ops telemetry.",
            "24-hour unattended production soak remains PENDING_DEPLOYMENT.",
        ],
    )
