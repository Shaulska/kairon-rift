"""Bounded, reproducible GRID archive inventory; no gameplay or model admission.

Reports are private structural diagnostics, not automatically publication-safe
artifacts. Provider-defined keys and taxonomy labels may themselves contain
source content or identifiers. All runtime reports remain outside the project.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import csv
import hashlib
import io
import json
from pathlib import Path
import re
from typing import Any

from .reader import GridArchiveReader, GridReadError, ReaderLimits

AUDIT_VERSION = "grid-structural-audit-1.0"
SAFE_KEY = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,79}$")
SAFE_TAXONOMY = re.compile(r"^[A-Za-z][A-Za-z0-9_!:-]{0,159}$")
TIMESTAMP = re.compile(r"^(\d{4})-(\d{2})-(\d{2})[Tt](\d{2}):(\d{2}):(\d{2})(?:\.(\d+))?([Zz]|[+-]\d{2}:\d{2})$")
META_FILES = ("characters", "games", "players", "rosters", "teams", "tournaments")


class AuditError(ValueError):
    """A payload-free, stable audit failure code."""
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class AuditLimits:
    max_envelopes: int | None = None
    max_depth: int = 32
    max_paths: int = 20000
    max_nodes_per_envelope: int = 200000
    max_identity_keys: int = 250000
    max_metadata_file_bytes: int = 64 * 1024 * 1024
    max_metadata_rows: int = 500000

    def __post_init__(self):
        for name, value in asdict(self).items():
            if name == "max_envelopes" and value is None:
                continue
            if type(value) is not int or value <= 0:
                raise ValueError("Audit limits must be positive integers")


def _plain(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {key: _plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    return value


def _hash(value: Any) -> str:
    return "sha256:" + hashlib.sha256(json.dumps(_plain(value), sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def _file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        while chunk := source.read(1024 * 1024):
            digest.update(chunk)
    return "sha256:" + digest.hexdigest()


def _kind(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, Mapping):
        return "object"
    if isinstance(value, (tuple, list)):
        return "array"
    return "unsupported"


def _identity(value: Any) -> str | None:
    return _hash([_kind(value), value]) if type(value) in (str, int) and value != "" else None


def _bool_label(value: Any, present: bool = True, *, csv_literals: bool = False) -> str:
    if not present:
        return "absent"
    if value is None:
        return "null"
    if value is True or csv_literals and isinstance(value, str) and value.casefold() == "true":
        return "true"
    if value is False or csv_literals and isinstance(value, str) and value.casefold() == "false":
        return "false"
    if value == "":
        return "empty"
    return "other"


def _taxonomy(value: Any) -> str:
    return value if isinstance(value, str) and SAFE_TAXONOMY.fullmatch(value) else "<missing-or-unrecognized>"


class TimestampProfile:
    def __init__(self):
        self.present = 0
        self.null = 0
        self.valid = 0
        self.invalid = 0
        self.fractions = Counter()
        self.offsets = Counter()
        self.earliest: tuple[Decimal, str] | None = None
        self.latest: tuple[Decimal, str] | None = None

    def add(self, value: Any) -> None:
        self.present += 1
        if value is None:
            self.null += 1
            return
        match = TIMESTAMP.fullmatch(value) if isinstance(value, str) else None
        if not match:
            self.invalid += 1
            return
        year, month, day, hour, minute, second, fraction, offset = match.groups()
        fraction = fraction or ""
        try:
            if len(fraction) > 18:
                raise ValueError("unsupported precision")
            if offset.casefold() == "z":
                zone = timezone.utc
            else:
                hours, minutes = map(int, offset[1:].split(":"))
                if hours > 23 or minutes > 59:
                    raise ValueError("invalid offset")
                zone = timezone((1 if offset[0] == "+" else -1) * timedelta(hours=hours, minutes=minutes))
            date = datetime(int(year), int(month), int(day), int(hour), int(minute), int(second), tzinfo=zone).astimezone(timezone.utc)
            instant = Decimal(int(date.timestamp())) + (Decimal("0." + fraction) if fraction else Decimal(0))
            normalized = date.strftime("%Y-%m-%dT%H:%M:%S") + ("." + fraction if fraction else "") + "Z"
        except (ValueError, OverflowError):
            self.invalid += 1
            return
        self.valid += 1
        self.fractions[str(len(fraction))] += 1
        self.offsets["UTC" if date.utcoffset() == timedelta(0) and offset in ("Z", "z", "+00:00", "-00:00") else "NONZERO_OFFSET"] += 1
        if self.earliest is None or instant < self.earliest[0]:
            self.earliest = instant, normalized
        if self.latest is None or instant > self.latest[0]:
            self.latest = instant, normalized

    def report(self) -> dict:
        return {"present_n": self.present, "null_n": self.null, "valid_rfc3339_n": self.valid,
            "unparsed_or_unsupported_n": self.invalid, "fractional_second_digits": dict(sorted(self.fractions.items())),
            "offset_categories": dict(sorted(self.offsets.items())),
            "earliest_utc": self.earliest[1] if self.earliest else None, "latest_utc": self.latest[1] if self.latest else None,
            "semantics": "Observed source timestamp syntax; not admitted as historical receipt or visibility time."}


def _timestamp_key(key: str) -> bool:
    normalized = re.sub(r"[_-]", "", key).casefold()
    return "timestamp" in normalized or normalized in {"occurredat", "receivedat", "availableat", "ingestat", "ingestedat", "startedat", "endedat", "createdat", "updatedat"}


class FieldCoverage:
    """Each ordinary field denominator is occurrences of its parent object."""
    def __init__(self, limits: AuditLimits):
        self.limits = limits
        self.parents = Counter()
        self.fields: dict[str, Counter] = defaultdict(Counter)
        self.field_parent: dict[str, str] = {}
        self.dynamic = set()
        self.timestamps: dict[str, TimestampProfile] = {}

    def add(self, data: Mapping) -> None:
        local_parents = Counter()
        local_fields: dict[str, Counter] = defaultdict(Counter)
        local_parent = {}
        timestamps = []
        dynamic = set()
        stack = [(data, "$", 0)]
        nodes = 0
        while stack:
            value, path, depth = stack.pop()
            nodes += 1
            if depth > self.limits.max_depth:
                raise AuditError("PROFILE_DEPTH_LIMIT")
            if nodes > self.limits.max_nodes_per_envelope:
                raise AuditError("PROFILE_NODE_LIMIT")
            if isinstance(value, Mapping):
                local_parents[path] += 1
                for key, child in value.items():
                    safe = key if SAFE_KEY.fullmatch(key) else "*"
                    child_path = path + "." + safe
                    if safe == "*":
                        dynamic.add(child_path)
                    local_parent[child_path] = path
                    local_fields[child_path][_kind(child)] += 1
                    if _timestamp_key(key):
                        timestamps.append((child_path, child))
                    stack.append((child, child_path, depth + 1))
            elif isinstance(value, (list, tuple)):
                for child in value:
                    stack.append((child, path + "[]", depth + 1))
        if len(set(self.fields) | set(local_fields)) > self.limits.max_paths:
            raise AuditError("PROFILE_PATH_LIMIT")
        # Commit only complete per-envelope coverage, never half a failed record.
        self.parents.update(local_parents)
        self.dynamic.update(dynamic)
        self.field_parent.update(local_parent)
        for path, counts in local_fields.items():
            self.fields[path].update(counts)
        for path, value in timestamps:
            self.timestamps.setdefault(path, TimestampProfile()).add(value)

    def report(self) -> dict:
        result = {}
        for path in sorted(self.fields):
            types = self.fields[path]
            present = sum(types.values())
            parent_n = self.parents[self.field_parent[path]]
            dynamic = path in self.dynamic
            result[path] = {"present_n": present, "null_n": types["null"], "types": dict(sorted(types.items())),
                "eligible_parent_objects_n": parent_n, "absent_n": None if dynamic else parent_n - present,
                "unit": "dynamic-map-entry occurrences; key names suppressed" if dynamic else "field occurrences in eligible parent objects"}
        return result

    def recognized_time_visibility(self) -> dict:
        categories = {"receipt": {"receivedat", "receipttimestamp", "receivedtimestamp"},
            "ingest": {"ingestat", "ingestedat", "ingesttimestamp"},
            "availability": {"availableat", "availabilitytimestamp"},
            "visibility": {"visibility", "visibilitymask", "visibilityscope", "teamvisible", "isvisible"}}
        result = {}
        for category, keys in categories.items():
            paths = [path for path in self.fields if re.sub(r"[_-]", "", path.rsplit(".", 1)[-1]).casefold() in keys]
            result[category] = {"recognized_paths": sorted(paths), "recognized_occurrences_n": sum(sum(self.fields[path].values()) for path in paths),
                "status": "RECOGNIZED_KEYS_OBSERVED" if paths else "NO_RECOGNIZED_KEY_IN_CHECKED_SCOPE",
                "semantic_admission": "UNVERIFIED; key matching alone does not establish the field's meaning"}
        return result


def _read_csv(path: Path, limits: AuditLimits, title_scoped: bool) -> tuple[list[dict], dict]:
    if not path.is_file():
        raise AuditError("METADATA_FILE_MISSING")
    with path.open("rb") as source:
        raw = source.read(limits.max_metadata_file_bytes + 1)
    if len(raw) > limits.max_metadata_file_bytes:
        raise AuditError("METADATA_BYTE_LIMIT")
    rows = []
    total = 0
    excluded = 0
    old_field_limit = csv.field_size_limit()
    csv.field_size_limit(1024 * 1024)
    try:
        with io.StringIO(raw.decode("utf-8-sig"), newline="") as source:
            reader = csv.DictReader(source)
            headers = reader.fieldnames
            if not headers or len(set(headers)) != len(headers) or any(not SAFE_KEY.fullmatch(name) for name in headers):
                raise AuditError("METADATA_HEADER_INVALID")
            if title_scoped and "title" not in headers:
                raise AuditError("METADATA_TITLE_MISSING")
            for row in reader:
                total += 1
                if total > limits.max_metadata_rows:
                    raise AuditError("METADATA_ROW_LIMIT")
                if None in row or any(value is None for value in row.values()):
                    raise AuditError("METADATA_ROW_INVALID")
                if title_scoped and row["title"] != "lol":
                    excluded += 1
                    continue
                rows.append(row)
    except (UnicodeError, csv.Error) as error:
        raise AuditError("METADATA_CSV_INVALID") from error
    finally:
        csv.field_size_limit(old_field_limit)
    coverage = {name: {"present_n": len(rows), "empty_n": sum(not row[name].strip() for row in rows),
        "literal_null_token_n": sum(row[name].strip().casefold() in {"null", "none", "nan"} for row in rows), "denominator_rows_n": len(rows)} for name in headers}
    return rows, {"sha256": "sha256:" + hashlib.sha256(raw).hexdigest(), "bytes": len(raw), "headers": headers,
        "all_title_rows_n": total, "lol_rows_n": len(rows), "excluded_other_title_rows_n": excluded,
        "title_filter": "title == 'lol'" if title_scoped else "lol/series.csv directory scope; no title column",
        "field_coverage": coverage, "data_use": "RETROSPECTIVE_INVENTORY_ONLY"}


def _game_key(row: dict) -> tuple[str, str, str]:
    return row.get("series_id", ""), row.get("session", ""), row.get("game_id", "")


def _metadata_game_summary(rows: list[dict]) -> dict:
    return {"game_rows_n": len(rows), "unique_series_ids_n": len({row["series_id"] for row in rows}),
        "unique_game_ids_n": len({row["game_id"] for row in rows}),
        "unique_series_session_game_keys_n": len({_game_key(row) for row in rows}),
        "session_valid": dict(sorted(Counter(_bool_label(row.get("session_valid"), "session_valid" in row, csv_literals=True) for row in rows).items())),
        "finished": dict(sorted(Counter(_bool_label(row.get("finished"), "finished" in row, csv_literals=True) for row in rows).items())),
        "missing_patch_n": sum(not row.get("patch", "").strip() for row in rows),
        "nonempty_patch_versions_n": len({row["patch"] for row in rows if row.get("patch", "").strip()}),
        "missing_winner_team_id_n": sum(not row.get("winner_team_id", "").strip() for row in rows),
        "missing_started_at_n": sum(not row.get("started_at", "").strip() for row in rows),
        "game_number_counts": dict(sorted(Counter(row.get("game_number", "") if row.get("game_number", "").isdigit() else "<missing-or-unrecognized>" for row in rows).items())),
        "series_with_invalid_session_rows_n": len({row["series_id"] for row in rows if _bool_label(row.get("session_valid"), csv_literals=True) == "false"})}


def _team_name_matches(row: dict, target: str) -> bool:
    token_prefix = re.compile(r"^" + re.escape(target) + r"(?:\s|$)", re.IGNORECASE)
    if token_prefix.match(row.get("name", "")):
        return True
    value = row.get("other_names", "")
    try:
        aliases = json.loads(value)
    except (ValueError, TypeError):
        aliases = [value]
    if not isinstance(aliases, list):
        aliases = [value]
    return any(token_prefix.match(token.strip()) for alias in aliases if isinstance(alias, str) for token in alias.split(";"))


def inventory_metadata(source_dir: Path | str, selected_series_ids: list[str], limits: AuditLimits | None = None) -> tuple[dict, dict[str, str]]:
    source_dir = Path(source_dir).resolve()
    limits = limits or AuditLimits()
    def metadata_file(relative_path: str) -> Path:
        path = (source_dir / relative_path).resolve()
        if not path.is_relative_to(source_dir):
            raise AuditError("METADATA_PATH_OUTSIDE_SOURCE")
        return path
    index, index_report = _read_csv(metadata_file("lol/series.csv"), limits, False)
    tables = {}
    reports = {"lol/series.csv": index_report}
    for name in META_FILES:
        tables[name], reports[f"meta/{name}.csv"] = _read_csv(metadata_file(f"meta/{name}.csv"), limits, True)
    if not {"series_id", "file", "teams"} <= set(index_report["headers"]):
        raise AuditError("SERIES_INDEX_SCHEMA_INVALID")
    required = {"games": {"series_id", "game_id", "session", "session_valid", "finished", "patch", "winner_team_id", "started_at", "team1_id", "team2_id"},
        "rosters": {"series_id", "game_id", "session", "player_id", "participation_status"}, "teams": {"team_id", "name", "other_names"}}
    for name, columns in required.items():
        if not columns <= set(reports[f"meta/{name}.csv"]["headers"]):
            raise AuditError("METADATA_REQUIRED_COLUMNS_MISSING")
    counts = Counter(row["series_id"] for row in index)
    selected = {}
    for series_id in sorted(set(selected_series_ids)):
        matches = [row for row in index if row["series_id"] == series_id]
        if len(matches) != 1:
            raise AuditError("SELECTED_SERIES_NOT_UNIQUE_OR_MISSING")
        selected[series_id] = matches[0]["file"]
    games = tables["games"]
    rosters = tables["rosters"]
    game_keys = {_game_key(row) for row in games}
    roster_counts = Counter(_game_key(row) for row in rosters)
    active_counts = Counter(_game_key(row) for row in rosters if row["participation_status"].casefold() == "active")
    roster_identity_counts = Counter((*_game_key(row), row["player_id"]) for row in rosters)
    cloud9_team_ids = {row["team_id"] for row in tables["teams"] if _team_name_matches(row, "Cloud9")}
    cloud9_games = [row for row in games if row["team1_id"] in cloud9_team_ids or row["team2_id"] in cloud9_team_ids]
    known_series_ids = set(counts)
    schedule_times = TimestampProfile()
    for row in index:
        if "scheduled_start" in row:
            schedule_times.add(row["scheduled_start"])
    report = {"scope": "Complete supplied metadata CSVs; only title=lol rows enter LoL aggregates.",
        "data_use": "Retrospective final-state inventory; not admitted as historical feature inputs or then-known lineups.",
        "files": reports, "series_index": {"rows_n": len(index), "unique_series_ids_n": len(counts),
            "duplicate_series_id_rows_n": sum(n - 1 for n in counts.values()), "selected_series_n": len(selected),
            "scheduled_start_syntax": schedule_times.report()},
        "games": _metadata_game_summary(games),
        "identity_and_lineup_incidents": {"roster_rows_n": len(rosters), "game_rows_denominator_n": len(games),
            "unique_series_session_game_keys_n": len(game_keys), "duplicate_roster_identity_rows_n": sum(n - 1 for n in roster_identity_counts.values()),
            "roster_identity_key": ["series_id", "session", "game_id", "player_id"],
            "roster_rows_per_known_game": dict(sorted(Counter(str(roster_counts[key]) for key in game_keys).items())),
            "active_roster_rows_per_known_game": dict(sorted(Counter(str(active_counts[key]) for key in game_keys).items())),
            "games_with_more_than_ten_active_rows_n": sum(active_counts[key] > 10 for key in game_keys),
            "games_without_roster_rows_n": sum(roster_counts[key] == 0 for key in game_keys),
            "roster_rows_with_unknown_game_key_n": sum(_game_key(row) not in game_keys for row in rosters),
            "game_rows_with_unindexed_series_n": sum(row["series_id"] not in known_series_ids for row in games),
            "participation_status_counts": dict(sorted(Counter(row["participation_status"].casefold() if row["participation_status"].casefold() in {"active", "inactive"} else "other-or-empty" for row in rosters).items())),
            "interpretation": "Source-labeled participation rows are counted without dropping extras; more than ten active rows require identity/lineup review."},
        "cloud9_metadata_cohort": {"definition": "Case-insensitive token prefix ^Cloud9(?:\\s|$) in the source team name or any trimmed semicolon-separated literal/decoded JSON alias, title=lol only; join candidate GRID team_id to game team1_id/team2_id. Whitespace-separated sponsor suffixes are included; Cloud90 and Cloud9ish are excluded. This is not a historical identity crosswalk.",
            "matched_team_records_n": len(cloud9_team_ids), **_metadata_game_summary(cloud9_games),
            "historical_identity_status": "Metadata identity only; no point-in-time crosswalk or lineup admission."},
        "selected_series_metadata": {series_id: {"source_path": selected[series_id], **_metadata_game_summary([row for row in games if row["series_id"] == series_id])} for series_id in selected},
    }
    return report, selected


class IdentityProfile:
    """Count repeated declared IDs without silently deduplicating source evidence."""
    def __init__(self, limit: int):
        self.limit = limit
        self.seen: dict[str, tuple[str, str | None]] = {}
        self.counts = Counter()

    def add(self, identifier: Any, content_hash: str, raw_hash: str | None = None) -> None:
        key = _identity(identifier)
        if key is None:
            self.counts["missing_or_invalid_id_n"] += 1
            return
        self.counts["valid_id_occurrences_n"] += 1
        previous = self.seen.get(key)
        if previous is not None:
            if previous[0] == content_hash:
                self.counts["repeated_id_same_content_n"] += 1
                if raw_hash is not None and previous[1] == raw_hash:
                    self.counts["repeated_id_same_raw_record_n"] += 1
            else:
                self.counts["repeated_id_conflicting_content_n"] += 1
        else:
            if len(self.seen) >= self.limit:
                raise AuditError("PROFILE_IDENTITY_LIMIT")
            self.seen[key] = content_hash, raw_hash

    def report(self) -> dict:
        return {"unique_ids_n": len(self.seen), **dict(sorted(self.counts.items())),
            "scope": "Declared ID occurrences within this file; collisions are observations, not a proven provider identity rule."}


class EnvelopeProfiler:
    def __init__(self, expected_series_id: str, limits: AuditLimits | None = None):
        self.expected_series_id = expected_series_id
        self.limits = limits or AuditLimits()
        self.coverage = FieldCoverage(self.limits)
        self.envelope_ids = IdentityProfile(self.limits.max_identity_keys)
        self.event_ids = IdentityProfile(self.limits.max_identity_keys)
        self.counts = Counter()
        self.taxonomy = Counter()
        self.full_state = Counter()
        self.reversal_types = Counter()
        self.reversal_resolution = Counter()
        self.reversal_target_types = Counter()
        self.prior_event_targets: dict[str, tuple[str, str, bool]] = {}
        self.sequence = Counter()
        self.previous_sequence = None
        self.session_ordinal = 0
        self.sessions: dict[int, dict] = {}
        self.maps: dict[tuple[int, str], dict] = {}
        self.game_ids = set()
        self.clock = Counter()
        self.clock_min = None
        self.clock_max = None
        self.clock_types = Counter()
        self.game_finished = Counter()
        self.series_valid = Counter()
        self.series_finished = Counter()
        self.player_fields: dict[str, Counter] = defaultdict(Counter)
        self.winner_keys: set[tuple[int, str, str]] = set()

    def _session(self) -> dict:
        return self.sessions.setdefault(self.session_ordinal, {"ordinal": self.session_ordinal,
            "start_observed": False, "end_observed": False, "event_objects_n": 0,
            "envelope_occurrences_n": 0, "last_envelope_ordinal": None,
            "last_series_valid": "absent", "last_series_finished": "absent"})

    def _preflight_identities(self, data: Mapping) -> None:
        """Reject a whole record before mutating counters on a resource limit."""
        cap = self.limits.max_identity_keys
        envelope_key = _identity(data.get("id"))
        if envelope_key and envelope_key not in self.envelope_ids.seen and len(self.envelope_ids.seen) >= cap:
            raise AuditError("PROFILE_IDENTITY_LIMIT")
        new_events, new_maps, new_winners = set(), set(), set()
        ordinal = self.session_ordinal
        events = data.get("events")
        for event in events if isinstance(events, (list, tuple)) else ():
            if not isinstance(event, Mapping):
                continue
            if event.get("type") == "grid-started-feed":
                ordinal += 1
                if ordinal > cap:
                    raise AuditError("PROFILE_SEGMENT_LIMIT")
            event_key = _identity(event.get("id"))
            if event_key and event_key not in self.event_ids.seen:
                new_events.add(event_key)
            series = event.get("seriesState")
            games = series.get("games") if isinstance(series, Mapping) else None
            for game in games if isinstance(games, (list, tuple)) else ():
                if not isinstance(game, Mapping):
                    continue
                game_key = _identity(game.get("id"))
                if not game_key:
                    continue
                key = ordinal, game_key
                if key not in self.maps:
                    new_maps.add(key)
                teams = game.get("teams")
                for team in teams if isinstance(teams, (list, tuple)) else ():
                    if isinstance(team, Mapping) and "won" in team:
                        team_key = _identity(team.get("id"))
                        winner_key = ordinal, game_key, team_key
                        if team_key and winner_key not in self.winner_keys:
                            new_winners.add(winner_key)
        if any(size > cap for size in (len(self.event_ids.seen) + len(new_events), len(self.maps) + len(new_maps), len(self.winner_keys) + len(new_winners))):
            raise AuditError("PROFILE_IDENTITY_LIMIT")

    def add(self, envelope) -> None:
        data = envelope.data
        # Identity and coverage limits both reject a whole envelope before any
        # profile counter changes. Coverage itself commits only after validation.
        self._preflight_identities(data)
        self.coverage.add(data)
        self.envelope_ids.add(data.get("id"), _hash(data), envelope.raw_sha256)
        self.counts["envelopes_n"] += 1
        ordinal = self.counts["envelopes_n"]
        if str(data.get("seriesId")) != self.expected_series_id:
            self.counts["series_id_mismatch_or_missing_n"] += 1
        sequence = data.get("sequenceNumber")
        if type(sequence) is int:
            self.sequence["integer_values_n"] += 1
            if self.previous_sequence is not None:
                if sequence < self.previous_sequence:
                    self.sequence["decreases_n"] += 1
                elif sequence == self.previous_sequence:
                    self.sequence["repeats_n"] += 1
                elif sequence > self.previous_sequence + 1:
                    self.sequence["gaps_n"] += 1
                    self.sequence["skipped_integer_values_n"] += sequence - self.previous_sequence - 1
            self.previous_sequence = sequence
        else:
            self.sequence["missing_or_noninteger_n"] += 1
            self.previous_sequence = None
        events = data.get("events")
        if not isinstance(events, (list, tuple)):
            self.counts["missing_or_nonarray_events_n"] += 1
            return
        self.counts["event_array_elements_n"] += len(events)
        for event_index, event in enumerate(events):
            if not isinstance(event, Mapping):
                self.counts["nonobject_event_elements_n"] += 1
                continue
            self.counts["event_objects_n"] += 1
            event_type = _taxonomy(event.get("type"))
            self.taxonomy[event_type] += 1
            if event_type == "grid-started-feed":
                self.session_ordinal += 1
                self.prior_event_targets = {}
                self._session()["start_observed"] = True
                self.counts["feed_start_events_n"] += 1
                if event_index:
                    self.counts["feed_start_not_first_event_in_envelope_n"] += 1
            session = self._session()
            session["event_objects_n"] += 1
            if session["last_envelope_ordinal"] != ordinal:
                session["envelope_occurrences_n"] += 1
                session["last_envelope_ordinal"] = ordinal
            if event_type == "grid-ended-feed":
                session["end_observed"] = True
                self.counts["feed_end_events_n"] += 1
            self.full_state[_bool_label(event.get("includesFullState"), "includesFullState" in event)] += 1
            content_hash = _hash(event)
            self.event_ids.add(event.get("id"), content_hash)
            reversal = "-!" in event_type
            if reversal:
                self.reversal_types[event_type] += 1
            if "revertedEventId" in event:
                self.counts["reverted_event_id_field_present_n"] += 1
                target = event["revertedEventId"]
                if target is None:
                    self.counts["reverted_event_id_null_n"] += 1
                else:
                    self.counts["reverted_event_id_nonnull_n"] += 1
                    target_key = _identity(target)
                    prior = self.prior_event_targets.get(target_key) if target_key else None
                    if target_key is None:
                        self.reversal_resolution["invalid_reference_type_n"] += 1
                    elif target_key == _identity(event.get("id")):
                        self.reversal_resolution["self_reference_n"] += 1
                    elif prior is None:
                        self.reversal_resolution["no_prior_target_in_observed_segment_n"] += 1
                    elif prior[2]:
                        self.reversal_resolution["prior_id_has_conflicting_contents_n"] += 1
                    else:
                        self.reversal_resolution["prior_target_found_in_observed_segment_n"] += 1
                        self.reversal_target_types[f"{event_type} -> {prior[1]}"] += 1
            elif reversal:
                self.reversal_resolution["reversal_type_missing_reference_field_n"] += 1
            event_key = _identity(event.get("id"))
            if event_key:
                previous = self.prior_event_targets.get(event_key)
                if previous is None and len(self.prior_event_targets) >= self.limits.max_identity_keys:
                    raise AuditError("PROFILE_IDENTITY_LIMIT")
                self.prior_event_targets[event_key] = (content_hash, event_type, previous is not None and (previous[2] or previous[0] != content_hash))
            series = event.get("seriesState")
            if not isinstance(series, Mapping):
                self.counts["events_without_series_state_object_n"] += 1
                continue
            self.counts["series_state_objects_n"] += 1
            for field, counter, last_key in (("valid", self.series_valid, "last_series_valid"), ("finished", self.series_finished, "last_series_finished")):
                counter[_bool_label(series.get(field), field in series)] += 1
                if field in series:
                    session[last_key] = _bool_label(series[field])
            games = series.get("games")
            if not isinstance(games, (list, tuple)):
                continue
            for game in games:
                if not isinstance(game, Mapping):
                    self.counts["nonobject_game_elements_n"] += 1
                    continue
                self._game(game)

    def _game(self, game: Mapping) -> None:
        self.counts["game_state_objects_n"] += 1
        game_key = _identity(game.get("id"))
        tracked = None
        if game_key:
            self.game_ids.add(game_key)
            key = self.session_ordinal, game_key
            if key not in self.maps and len(self.maps) >= self.limits.max_identity_keys:
                raise AuditError("PROFILE_IDENTITY_LIMIT")
            tracked = self.maps.setdefault(key, {"started": "absent", "finished": "absent", "winner_flags": {}})
            for field in ("started", "finished"):
                if field in game:
                    tracked[field] = _bool_label(game[field])
        else:
            self.counts["game_objects_without_valid_id_n"] += 1
        self.game_finished[_bool_label(game.get("finished"), "finished" in game)] += 1
        clock = game.get("clock")
        if isinstance(clock, Mapping):
            self.clock["clock_objects_n"] += 1
            for name, value in clock.items():
                safe = name if SAFE_KEY.fullmatch(name) else "<dynamic-key>"
                self.clock_types[f"{safe}:{_kind(value)}"] += 1
            if "currentSeconds" in clock:
                value = clock["currentSeconds"]
                self.clock["current_seconds_present_n"] += 1
                if type(value) in (int, float):
                    self.clock["numeric_values_n"] += 1
                    self.clock["negative_values_n"] += value < 0
                    self.clock["zero_values_n"] += value == 0
                    self.clock["fractional_values_n"] += value != int(value)
                    self.clock_min = value if self.clock_min is None else min(self.clock_min, value)
                    self.clock_max = value if self.clock_max is None else max(self.clock_max, value)
                else:
                    self.clock["null_or_nonnumeric_n"] += 1
        teams = game.get("teams")
        if not isinstance(teams, (list, tuple)):
            return
        for team in teams:
            if not isinstance(team, Mapping):
                continue
            if tracked is not None and "won" in team:
                team_id = _identity(team.get("id"))
                if team_id:
                    self.winner_keys.add((self.session_ordinal, game_key, team_id))
                    tracked["winner_flags"][team_id] = _bool_label(team["won"])
            players = team.get("players")
            if not isinstance(players, (list, tuple)):
                continue
            for player in players:
                if not isinstance(player, Mapping):
                    continue
                self.counts["player_state_objects_n"] += 1
                for name in ("money", "position", "inventory", "currentHealth", "roles", "character", "participationStatus"):
                    self.player_fields[name]["present_n"] += name in player
                    self.player_fields[name]["null_n"] += name in player and player[name] is None

    def report(self) -> dict:
        session_summaries = [{key: value for key, value in self.sessions[ordinal].items() if key != "last_envelope_ordinal"} for ordinal in sorted(self.sessions)]
        final_finished = Counter(item["finished"] for item in self.maps.values())
        final_started = Counter(item["started"] for item in self.maps.values())
        finished_with_single_winner = sum(item["finished"] == "true" and sum(flag == "true" for flag in item["winner_flags"].values()) == 1 for item in self.maps.values())
        duplicate_families = []
        for left, right in (("player-completed-destroyTower", "player-destroyed-tower"), ("team-completed-destroyTower", "team-destroyed-tower"), ("player-completed-destroyNexus", "player-destroyed-base")):
            if self.taxonomy[left] and self.taxonomy[right]:
                duplicate_families.append({"families": [left, right], "occurrences": [self.taxonomy[left], self.taxonomy[right]], "interpretation": "Both families occur; event-identity reconciliation is required before summing objective counts."})
        typed_dragons = {name: count for name, count in self.taxonomy.items() if name.startswith("player-completed-slay") and ("Drake" in name or "ElderDragon" in name)}
        if self.taxonomy["player-completed-slayDragon"] and typed_dragons:
            duplicate_families.append({"families": ["player-completed-slayDragon", "typed-dragon-families"], "occurrences": [self.taxonomy["player-completed-slayDragon"], sum(typed_dragons.values())], "interpretation": "Generic and typed dragon families coexist; these totals are not distinct objective counts."})
        return {"denominators": dict(sorted(self.counts.items())), "field_coverage": self.coverage.report(),
            "coverage_definition": "Ordinary JSON key coverage uses eligible parent-object occurrences, not unique players/maps or all archive files. Arrays use [] paths; nonmatching lexical keys are masked, but matching provider-defined keys may still contain identifiers.",
            "event_type_counts": dict(sorted(self.taxonomy.items())),
            "includes_full_state": {"denominator_event_objects_n": self.counts["event_objects_n"], "counts": dict(sorted(self.full_state.items())), "partial_omission_policy": "Inventory observations only; an absent partial field is not a deletion."},
            "timestamps": {path: profile.report() for path, profile in sorted(self.coverage.timestamps.items())},
            "receipt_ingest_availability_visibility": self.coverage.recognized_time_visibility(),
            "game_clock": {"path": "$.events[].seriesState.games[].clock.currentSeconds", **dict(sorted(self.clock.items())),
                "field_types": dict(sorted(self.clock_types.items())), "minimum": self.clock_min, "maximum": self.clock_max,
                "unit_evidence": "The source field is explicitly named currentSeconds; no clock-domain or canonical conversion is admitted.",
                "negative_value_policy": "Retain negative pregame observations; never clamp to canonical zero."},
            "player_field_coverage": {name: {**dict(counts), "denominator_player_object_occurrences_n": self.counts["player_state_objects_n"]} for name, counts in sorted(self.player_fields.items())},
            "sequence": {**dict(sorted(self.sequence.items())), "scope": "Consecutive envelope sequenceNumber integers in file order; gaps/resets are observations, not inferred missing events."},
            "observed_feed_segments": {"segmentation_basis": "Explicit grid-started-feed events; ordinals are audit-local, not verified provider session IDs.", "segments": session_summaries},
            "envelope_id_integrity": self.envelope_ids.report(), "event_id_integrity": self.event_ids.report(),
            "reversals": {"type_counts": dict(sorted(self.reversal_types.items())), "reference_resolution": dict(sorted(self.reversal_resolution.items())),
                "reference_target_type_pairs": dict(sorted(self.reversal_target_types.items())), "interpretation": "Only explicit revertedEventId references to prior events inside the observed feed segment are checked. No rollback is executed or guessed."},
            "map_inventory": {"unique_observed_game_ids_n": len(self.game_ids), "observed_segment_game_keys_n": len(self.maps),
                "game_finished_field_observations": dict(sorted(self.game_finished.items())),
                "last_observed_started_counts": dict(sorted(final_started.items())), "last_observed_finished_counts": dict(sorted(final_finished.items())),
                "finished_keys_with_one_observed_winner_n": finished_with_single_winner,
                "interpretation": "Observed game IDs may include unstarted placeholders or invalid feed fragments. They are not independent valid-match counts."},
            "series_state_flags": {"valid_observations": dict(sorted(self.series_valid.items())), "finished_observations": dict(sorted(self.series_finished.items()))},
            "objective_counting_hazards": duplicate_families,
            "canonical_gameplay_admission": "NOT_ADMITTED", "historical_team_perspective": "UNVERIFIED"}


def profile_archive(path: Path | str, source_commit: str, source_path: str, series_id: str,
                    limits: AuditLimits | None = None, reader_limits: ReaderLimits | None = None) -> dict:
    limits = limits or AuditLimits()
    reader = GridArchiveReader(path, source_commit=source_commit, source_path=source_path, limits=reader_limits or ReaderLimits())
    profiler = EnvelopeProfiler(series_id, limits)
    reason = None
    iterator = reader.iter_envelopes()
    try:
        while True:
            if limits.max_envelopes is not None and profiler.counts["envelopes_n"] >= limits.max_envelopes:
                reason = "PROFILE_ENVELOPE_LIMIT"
                break
            try:
                envelope = next(iterator)
            except StopIteration:
                break
            profiler.add(envelope)
    except (GridReadError, AuditError) as error:
        reason = error.code
    finally:
        iterator.close()
    stats = asdict(reader.stats)
    # Omit detailed failing-record locators; the structural report is still
    # private because provider-defined keys/taxonomy may contain source content.
    stats.pop("error_line_number", None)
    completed = reader.stats.completed and reason is None
    return {"source_path": source_path, "selected_series_id": series_id,
        "read_status": "COMPLETE_SELECTED_FILE" if completed else "INCOMPLETE_SELECTED_FILE",
        "stop_reason": reason or reader.stats.stop_reason, "reader": stats,
        "profiled_envelopes_n": profiler.counts["envelopes_n"],
        "profile_scope": "All envelopes in the selected file" if completed else "Partial prefix only; all denominators apply only to that profiled prefix",
        "profile": profiler.report()}


def validate_external_locations(source_dir: Path | str, output: Path | str, repository_root: Path | str) -> tuple[Path, Path]:
    source_dir, output, repository_root = Path(source_dir).resolve(), Path(output).resolve(), Path(repository_root).resolve()
    if source_dir == repository_root or source_dir.is_relative_to(repository_root):
        raise AuditError("SOURCE_MUST_BE_OUTSIDE_REPOSITORY")
    if output == repository_root or output.is_relative_to(repository_root):
        raise AuditError("REPORT_MUST_BE_OUTSIDE_REPOSITORY")
    if output == source_dir or output.is_relative_to(source_dir):
        raise AuditError("REPORT_MUST_BE_OUTSIDE_SOURCE")
    if not source_dir.is_dir():
        raise AuditError("SOURCE_DIRECTORY_MISSING")
    return source_dir, output


def build_audit(source_dir: Path | str, source_commit: str, selected_series_ids: list[str],
                limits: AuditLimits | None = None, reader_limits: ReaderLimits | None = None) -> dict:
    if not re.fullmatch(r"[0-9a-f]{40}", source_commit):
        raise AuditError("SOURCE_COMMIT_INVALID")
    if not selected_series_ids:
        raise AuditError("SELECTED_SERIES_REQUIRED")
    limits, reader_limits = limits or AuditLimits(), reader_limits or ReaderLimits()
    source_dir = Path(source_dir).resolve()
    metadata, selected = inventory_metadata(source_dir, selected_series_ids, limits)
    files = []
    for series_id, relative_path in sorted(selected.items()):
        path = (source_dir / relative_path).resolve()
        if not path.is_relative_to(source_dir) or Path(relative_path).is_absolute():
            raise AuditError("ARCHIVE_PATH_OUTSIDE_SOURCE")
        files.append(profile_archive(path, source_commit, relative_path, series_id, limits, reader_limits))
    complete = all(item["read_status"] == "COMPLETE_SELECTED_FILE" for item in files)
    report = {"schema_version": "1.0", "audit_version": AUDIT_VERSION,
        "source": {"repository": "cloud9esports/stl-hackathon-2026-grid-starter", "commit": source_commit,
            "commit_verification": "Caller-provided pin; retained source files are independently hashed by this audit.", "title_filter": "lol"},
        "status": "COMPLETE_SELECTED_SCOPE" if complete else "INCOMPLETE_SELECTED_SCOPE",
        "selection": {"method": "Caller-selected purposive files, not a representative or random sample", "series_ids": sorted(selected),
            "checked_selected_files_n": len(files), "metadata_series_inventory_n": metadata["series_index"]["unique_series_ids_n"]},
        "resource_limits": {"profile": asdict(limits), "reader": asdict(reader_limits)},
        "metadata_inventory": metadata, "selected_files": files,
        "totals": {"profiled_envelopes_n": sum(item["profiled_envelopes_n"] for item in files),
            "profiled_event_objects_n": sum(item["profile"]["denominators"].get("event_objects_n", 0) for item in files),
            "compressed_bytes_read": sum(item["reader"]["compressed_bytes"] for item in files),
            "expanded_bytes_read": sum(item["reader"]["expanded_bytes"] for item in files)},
        "admission": {"canonical_gameplay": "NOT_ADMITTED", "historical_features": "NOT_ADMITTED", "team_visibility": "UNVERIFIED", "model_training": "NOT_ADMITTED"},
        "report_handling": "PRIVATE_STRUCTURAL_DIAGNOSTIC: provider-defined keys and taxonomy labels may contain identifiers or source content. Not automatically safe for prompts, repository commits or publication. Release only an explicitly reviewed known-field/count projection.",
        "interpretation": "Read completion means the stated files were processed within bounds. It does not mean their gameplay, sessions, identities, chronology or rights are admitted. Archive import time is not historical receipt time.",
    }
    report["audit_content_hash"] = _hash(report)
    return report
