# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""Read one immutable offline KB generation per request."""
from collections import Counter, defaultdict
from contextlib import closing, contextmanager
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from hashlib import file_digest
import json
from math import sqrt
from pathlib import Path
import stat
import sqlite3

from .domain import DomainError
from .soloq_models import SoloqQuery, SoloqSignalsResponse
from .kb_models import (
    LEAGUES, KbChampionRelationsResponse, KbChampionsResponse, KbHorizon,
    KbMatchupDetailAvailability, KbMatchupEntry, KbMatchupSampleMatch,
    KbMatchupSoloqReference, KbMatchupsQuery, KbMatchupsResponse, KbQuery, KbStatusResponse,
)
from .patch_regimes import canonical_patch, evaluate_patch_horizon, parse_patch_version

TOTALS = """
    sum(games) games, sum(wins) wins, sum(lane_delta_15m_n) lane_delta_15m_n,
    sum(lane_delta_15m_avg * lane_delta_15m_n) / nullif(sum(lane_delta_15m_n),0) lane_delta_15m_avg
"""
_LANES_1V1 = ("TOP", "JUNGLE", "MIDDLE", "BOTTOM", "SUPPORT")
_ROLE_ORDER = {role: idx for idx, role in enumerate(_LANES_1V1)}
_DUO_ROLES = {
    "BOT_2V2": ("BOTTOM", "SUPPORT"),
    "MID_JGL_2V2": ("MIDDLE", "JUNGLE"),
}


def summary(cid, n, wins):
    interval = rate = None
    if n:
        z = 1.959963984540054
        p = wins / n
        center = wins + z*z/2
        margin = z * sqrt(n*p*(1-p) + z*z/4)
        interval = [max(0., (center-margin)/(n+z*z)), min(1., (center+margin)/(n+z*z))]
        rate = (wins + 5.) / (n + 10.)
    return dict(champion_id=cid, games=n, wins=wins, prior_weight_m=10., shrunk_win_rate=rate,
                wilson_95=interval, sparse_support=n < 5)


def record(cid, row):
    n, wins = (row["games"], row["wins"]) if row else (0, 0)
    return dict(**summary(cid, n, wins),
                lane_delta_15m_avg=row["lane_delta_15m_avg"] if row else None,
                lane_delta_15m_n=row["lane_delta_15m_n"] if row else 0)


def signature(path):
    info = path.stat()
    if not stat.S_ISREG(info.st_mode):
        raise ValueError("Expected a regular file")
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


@lru_cache(maxsize=8)
def verified_digest(path, generation):
    # Hash only on publication/change. Each request also checks for replacement during open.
    with path.open("rb") as stream:
        digest = file_digest(stream, "sha256").hexdigest()
    if digest != json.loads(Path(str(path)+".sha256.json").read_text())["sqlite_sha256"]:
        raise ValueError("Receipt mismatch")
    return digest


def scope(league, digest=None, counts=None, licenses=(), quarantine=None, synthetic=False):
    return dict(synthetic=synthetic, cohort_exclusion_policy="TIER1_MAJOR_ONLY", admitted_leagues=list(LEAGUES),
                selected_cohort=league, excluded_scope="NON_TIER1_AND_ACADEMY_EXCLUDED",
                evidence_basis="DESCRIPTIVE_PRO_COHORT", sqlite_sha256=digest,
                license_tags=sorted(licenses), league_counts=dict(counts or {}),
                total_matches=sum((counts or {}).values()), quarantine_summary=quarantine or {})


def bounds(query, reset):
    floor = canonical_patch(query.from_patch) if query.from_patch is not None else reset
    ceiling = canonical_patch(query.to_patch) if query.to_patch is not None else None
    low = parse_patch_version(floor) if floor else (0, 0)
    high = parse_patch_version(ceiling) if ceiling else (99, 99)
    if low > high:
        raise DomainError("INVALID_SCHEMA", "From patch exceeds the end of the horizon.")
    return floor, ceiling, low, high


def summaries_cross_cutoff(db, where, params, history_cutoff):
    """Summary tables cannot subtract late or undated rows from a historical view.
    When a public source omits released_at_utc, bound match completion by
    game_date_utc + 2h maximum match duration plus the 24h embargo."""
    cutoff = datetime.fromisoformat(history_cutoff)
    release_barrier = (cutoff - timedelta(hours=24)).isoformat()
    start_barrier = (cutoff - timedelta(hours=26)).isoformat()
    return db.execute(f"""
        SELECT 1 FROM kb_pro_matches WHERE {where}
        AND (
            (released_at_utc IS NOT NULL AND (julianday(released_at_utc) IS NULL OR julianday(released_at_utc) >= julianday(?)))
            OR (released_at_utc IS NULL AND (julianday(game_date_utc) IS NULL OR julianday(game_date_utc) >= julianday(?)))
        )
        LIMIT 1
    """, [*params, release_barrier, start_barrier]).fetchone() is not None


def window(db, query, reset, limits, digest, *, status=False):
    _, _, low, high = limits
    condition = "(patch_major,patch_minor) <= (?,?)"
    params = [*high]
    if query.league != "ALL_TIER1":
        condition += " AND league=?"
        params.append(query.league)
    counts, patches = Counter(), Counter()
    licenses = set()
    for patch, league, tag, n in db.execute(f"""
        SELECT patch_id,league,license_tag,count(*) FROM kb_pro_matches WHERE {condition}
        GROUP BY patch_id,league,license_tag""", params):
        patches[patch] += n
        if parse_patch_version(patch) >= low:
            counts[league] += n
            licenses.add(tag)
    quarantine = dict(db.execute("""SELECT reason,count(*) FROM kb_quarantined_records
        WHERE provider!='PRO_PLAYER_SOLOQ' GROUP BY reason"""))
    synthetic = json.loads(db.execute("SELECT value FROM kb_meta WHERE key='synthetic'").fetchone()[0])
    meta = scope(query.league, digest, counts, licenses, quarantine, synthetic)
    if status:
        return meta
    meta["horizon"] = patch_horizon(patches, reset, limits, stage=True)
    meta["role"] = query.role
    condition += " AND (patch_major,patch_minor) >= (?,?)"
    return meta, condition, [*params, *low]


def patch_horizon(patches, reset, limits, *, stage=False):
    floor, ceiling, _, high = limits
    # Weight distinct patch classifications by map count without expanding the corpus.
    horizon = evaluate_patch_horizon(patches, reset, floor)
    pre = active = excluded = 0
    for patch, n in patches.items():
        group = evaluate_patch_horizon([patch], reset, floor)
        pre += n * group.pre_reset_maps
        active += n * group.active_era_maps
        excluded += n * group.pre_reset_excluded_count
    crosses = horizon.crosses_regime_reset_boundary and high >= parse_patch_version(reset)
    warnings = [w for w in horizon.regime_warnings if crosses or w != "CROSSES_REGIME_RESET_BOUNDARY"]
    if stage and reset and not active and high >= parse_patch_version(reset):
        warnings.append("NEW_REGIME_INSUFFICIENT_PRO_SAMPLE")
    return KbHorizon(effective_from_patch=horizon.effective_from_patch, to_patch=ceiling,
        active_reset_patch=reset, crosses_regime_reset_boundary=crosses, warnings=warnings,
        pre_reset_matches=pre, active_era_matches=active, pre_reset_excluded_matches=excluded)


def profiles(db, limits, cid=None):
    _, _, low, high = limits
    edition = db.execute("""SELECT patch_id FROM kb_champion_structural
        WHERE (patch_major,patch_minor) >= (?,?) AND (patch_major,patch_minor) <= (?,?)
        ORDER BY patch_major DESC,patch_minor DESC LIMIT 1""", (*low,*high)).fetchone()
    if not edition:
        return {}
    result = {}
    for row in db.execute("""SELECT * FROM kb_champion_structural WHERE patch_id=?
                            AND (? IS NULL OR champion_id=?) ORDER BY champion_id""", (edition[0], cid, cid)):
        data = dict(row)
        del data["patch_major"], data["patch_minor"]
        data["tags"] = json.loads(data.pop("tags_json"))
        result[row["champion_id"]] = data
    return result


class KbService:
    def __init__(self, path: Path | None, *, public_only: bool = False):
        self.path = path
        self.public_only = public_only

    @contextmanager
    def read(self):
        try:
            if self.path is None:
                raise ValueError("Unconfigured")
            path = self.path.resolve()
            if any(Path(str(path) + suffix).exists() for suffix in ("-wal", "-shm", "-journal")):
                raise ValueError("Expected a closed, standalone database")
            generation = signature(path), signature(Path(str(path)+".sha256.json"))
            digest = verified_digest(path, generation)
            with path.open("rb") as stream:
                header = stream.read(100)
            if len(header) != 100 or header[:16] != b"SQLite format 3\x00" or header[18:20] != b"\x01\x01":
                raise ValueError("Expected a standalone rollback-journal SQLite database")
            with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True, timeout=3)) as db:
                db.row_factory = sqlite3.Row
                db.execute("PRAGMA temp_store=MEMORY")
                if (signature(path) != generation[0]
                        or dict(db.execute("SELECT * FROM kb_meta"))["schema"] != "tier1-v1"):
                    raise ValueError("KB generation unavailable")
                # Precomputed aggregates cannot be filtered by provider after ingestion.
                # Check the same generation being served, including any quarantines.
                if self.public_only and json.loads(dict(db.execute("SELECT * FROM kb_meta"))["synthetic"]) is not True:
                    if db.execute("""SELECT 1 FROM kb_pro_matches
                            WHERE provider != 'LEAGUEPEDIA' OR license_tag != 'CC_BY_SA_3_0'
                            UNION ALL SELECT 1 FROM kb_quarantined_records
                            WHERE provider NOT IN ('LEAGUEPEDIA','PRO_PLAYER_SOLOQ') LIMIT 1""").fetchone():
                        raise ValueError("Private KB edition")
                yield db, digest
        except (sqlite3.Error, OSError, ValueError, KeyError, TypeError, DomainError) as exc:
            raise DomainError("SOURCE_UNAVAILABLE", "Local Tier-1 Knowledge Base unavailable.", 503) from exc

    def status(self, league, reset):
        if self.path is None:
            return KbStatusResponse(**scope(league), configured=False, available_patches=[],
                                    structural_champions_count=0, active_reset_patch=reset)
        with self.read() as (db, digest):
            query = KbQuery(league=league)
            meta = window(db, query, reset, bounds(query, None), digest, status=True)
            patches = [r[0] for r in db.execute("""SELECT patch_id FROM kb_champion_structural
                GROUP BY patch_id ORDER BY patch_major,patch_minor""")]
            n = db.execute("SELECT count(DISTINCT champion_id) FROM kb_champion_structural").fetchone()[0]
            built = db.execute("SELECT value FROM kb_meta WHERE key='built_at_utc'").fetchone()
            latest = db.execute(
                "SELECT max(game_date_utc) FROM kb_pro_matches WHERE ?='ALL_TIER1' OR league=?",
                (league, league),
            ).fetchone()[0]
            return KbStatusResponse(**meta, configured=True, available_patches=patches,
                                    latest_match_utc=latest, built_at_utc=built[0] if built else None,
                                    structural_champions_count=n, active_reset_patch=reset)

    def champions(self, query: KbQuery, reset, *, by_presence: bool = False):
        limits = bounds(query, reset)
        with self.read() as (db, digest):
            meta, where, params = window(db, query, reset, limits, digest)
            structural = profiles(db, limits)
            if query.role != "ALL":
                where += " AND (role=? OR role IS NULL)"
                params.append(query.role)
            total = meta["total_matches"]
            # Rank before LIMIT. Bans are shared across roles, picks use the selected role.
            first = "sum(games) + sum(bans) DESC, " if by_presence else ""
            rows = {r["champion_id"]: r for r in db.execute(f"""
                SELECT champion_id, {TOTALS}, sum(bans) bans, sum(blind_picks) blind, sum(response_picks) responses
                FROM kb_champion_summary WHERE {where} GROUP BY champion_id
                HAVING sum(games)>0 OR ?='ALL'
                ORDER BY {first}sum(games) DESC, sum(bans) DESC, champion_id LIMIT ?
            """, [*params,query.role,query.limit])}
            champions = []
            for cid in rows if total else list(structural)[:query.limit]:
                row = rows.get(cid)
                base = record(cid, row)
                bans, blind, responses = (row["bans"],row["blind"],row["responses"]) if row else (0,0,0)
                champions.append(dict(**base, bans=bans, blind_picks=blind, response_picks=responses,
                    presence_rate=(base["games"] + bans)/total if total else None,
                    blind_rate=blind/(blind+responses) if blind+responses else None,
                    structural_profile=structural.get(cid)))
            return KbChampionsResponse(**meta, champions=champions)

    def relations(self, cid: str, query: KbQuery, reset, *, lane_only: bool = False):
        limits = bounds(query, reset)
        with self.read() as (db, digest):
            meta, where, params = window(db, query, reset, limits, digest)
            if query.role != "ALL":
                where += " AND role_a=?"
                params.append(query.role)

            def pairs(kind, other):
                if lane_only and kind != "matchup":
                    return []
                lane = " AND role_a = role_enemy" if lane_only else ""
                rows = db.execute(f"""SELECT champ_{other} cid, role_{other} role, {TOTALS}
                    FROM kb_pairwise_{kind} WHERE champ_a=? AND {where}{lane}
                    GROUP BY champ_{other},role_{other} ORDER BY sum(games) DESC,cid,role LIMIT ?""",
                    [cid,*params,query.limit])
                return [dict(**record(r["cid"], r), role=r["role"]) for r in rows]

            return KbChampionRelationsResponse(**meta, champion_id=cid,
                structural_profile=profiles(db, limits, cid).get(cid),
                synergies=pairs("synergy","b"), matchups=pairs("matchup","enemy"))

    def matchups(self, query: KbMatchupsQuery, reset, *, include_soloq: bool):
        lane = query.lane or ("BOT_2V2" if query.mode == "2v2" else "TOP")
        if query.mode == "1v1" and lane not in _LANES_1V1:
            raise DomainError(
                "INVALID_SCHEMA",
                "1v1 matchups require a single role lane (TOP, JUNGLE, MIDDLE, BOTTOM, SUPPORT).",
            )
        if query.mode == "2v2" and lane not in _DUO_ROLES:
            raise DomainError(
                "INVALID_SCHEMA",
                "2v2 matchups require BOT_2V2 or MID_JGL_2V2.",
            )
        limits = bounds(query, reset)
        availability = KbMatchupDetailAvailability()
        if self.path is None:
            return KbMatchupsResponse(
                **scope(query.league),
                configured=False,
                horizon=patch_horizon({}, reset, limits, stage=True),
                mode=query.mode,
                lane=lane,
                detail_availability=availability,
                matchups=[],
            )
        with self.read() as (db, digest):
            base_query = KbQuery(
                league=query.league, role="ALL",
                from_patch=query.from_patch, to_patch=query.to_patch, limit=query.limit,
            )
            meta, where, params = window(db, base_query, reset, limits, digest)
            meta.pop("role")
            champ_filter = _resolve_champion_filter(db, query.champion_id)
            opp_filter = _resolve_champion_filter(db, query.opponent_id)
            if query.mode == "1v1":
                entries = _matchups_1v1(db, where, params, lane, champ_filter, opp_filter, query.limit)
            else:
                entries = _matchups_2v2(
                    db, where, params, _DUO_ROLES[lane],
                    (champ_filter, _resolve_champion_filter(db, query.ally_partner_id)),
                    (opp_filter, _resolve_champion_filter(db, query.opponent_partner_id)), query.limit)
            referenced = {cid for entry in entries for cid in (*entry["ally_champions"], *entry["enemy_champions"])}
            soloq_refs = _soloq_reference_map(db, limits, query.league, referenced) if include_soloq else {}
            for entry in entries:
                seen = []
                for cid in (*entry["ally_champions"], *entry["enemy_champions"]):
                    if cid not in seen:
                        seen.append(cid)
                entry["soloq_reference"] = [soloq_refs[cid] for cid in seen if cid in soloq_refs]
            return KbMatchupsResponse(
                **meta,
                configured=True,
                mode=query.mode,
                lane=lane,
                detail_availability=availability,
                matchups=[KbMatchupEntry(**entry) for entry in entries],
            )

    def soloq_signals(self, query: SoloqQuery, reset):
        limits = bounds(query, reset)
        reference = None
        if query.as_of_utc is not None:
            try:
                reference = datetime.fromisoformat(query.as_of_utc)
                if reference.tzinfo is None:
                    raise ValueError
                reference = reference.astimezone(UTC)
            except (ValueError, OverflowError):
                raise DomainError("INVALID_SCHEMA", "Supply an offset-aware SoloQ cutoff.") from None
        if self.path is None:
            return _signals(query, reset, limits, reference)
        with self.read() as (db, digest):
            synthetic = json.loads(dict(db.execute("SELECT * FROM kb_meta"))["synthetic"])
            tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if not tables.intersection({"kb_pro_player_accounts", "kb_pro_soloq_matches"}):
                return _signals(query, reset, limits, reference, digest, synthetic)
            where, params = ["1"], []
            if query.league != "ALL_TIER1":
                where.append("a.league=?")
                params.append(query.league)
            if query.team_id:
                where.append("a.team_id=?")
                params.append(query.team_id)
            if reference:
                # Undated aliases cannot establish a historical identity. Apply the
                # knowledge cutoff to account counts as well as every aggregate.
                where.append("rtrim(a.verified_at_utc,'Z') <= ?")
                params.append(reference.isoformat().removesuffix("+00:00"))
            tracked = dict(db.execute(f"""SELECT link_status,count(*) FROM kb_pro_player_accounts a
                WHERE {' AND '.join(where)} GROUP BY link_status""", params))
            where.append("(patch_major,patch_minor) <= (?,?)")
            params.extend(limits[3])
            if query.role != "ALL":
                where.append("m.role=?")
                params.append(query.role)
            if query.champion_id:
                where.append("champion_id=?")
                params.append(query.champion_id)
            if reference:
                # Ingested times are UTC. Remove Z so fractional seconds sort after whole seconds.
                where.append("rtrim(played_at_utc,'Z') <= ?")
                params.append(reference.isoformat().removesuffix("+00:00"))
            # A later account verification is not proof of roster membership
            # on an earlier match day. No historical interval is supplied here.
            where.append("(a.verified_at_utc IS NULL OR rtrim(a.verified_at_utc,'Z') <= rtrim(m.played_at_utc,'Z'))")
            source = f"""FROM kb_pro_soloq_matches m JOIN kb_pro_player_accounts a USING(pro_player_id)
                         WHERE {' AND '.join(where)}"""
            allowed = ["VERIFIED_PRO_ACCOUNT"]
            if query.include_unverified_aliases:
                allowed.append("UNVERIFIED_ALIAS")
            patches, excluded = Counter(), Counter()
            latest = None
            for patch, status, n, last in db.execute(f"""
                    SELECT patch_id,link_status,count(*),max(rtrim(played_at_utc,'Z'))
                    {source} GROUP BY patch_id,link_status""", params):
                inside = parse_patch_version(patch) >= limits[2]
                if status in allowed:
                    patches[patch] += n
                    if inside:
                        latest = max(latest, last) if latest else last
                elif inside:
                    excluded[status] += n
            if not reference and latest:
                reference = datetime.fromisoformat(latest + "Z")
            placeholders = ",".join("?" for _ in allowed)
            rows = db.execute(f"""SELECT m.pro_player_id,player_name,team_id,m.league,m.role,link_status,
                verified_at_utc,verification_source,played_at_utc,champion_id,win,items_json,runes_json
                {source} AND (patch_major,patch_minor) >= (?,?) AND link_status IN ({placeholders})""",
                [*params, *limits[2], *allowed])
            return _signals(query, reset, limits, reference, digest, synthetic, tracked, patches, excluded, rows)


class _Practice:
    """Keep counters per group instead of retaining a season of participant rows."""
    def __init__(self):
        self.games = self.wins = self.recent = self.verified = 0
        self.first = None
        self.items = Counter()
        self.runes = Counter()

    def add(self, row, played, recent, items, runes):
        self.games += 1
        self.wins += row["win"]
        self.recent += recent
        self.verified += row["link_status"] == "VERIFIED_PRO_ACCOUNT"
        self.first = min(self.first, played) if self.first else played
        self.items.update(items)
        self.runes.update(runes)

    def details(self):
        def top(counts):
            return sorted(counts, key=lambda n: (-counts[n], n))[:5]

        return dict(first_seen_on_patch=self.first.isoformat().replace("+00:00", "Z"),
                    last_7d_games=self.recent, top_items=top(self.items), top_runes=top(self.runes))


def _signals(query, reset, limits, reference, digest=None, synthetic=False, tracked=None,
             patches=None, excluded=None, rows=()):
    tracked = tracked or {}
    excluded = excluded or Counter()
    horizon = patch_horizon(patches or {}, reset, limits)
    if query.include_unverified_aliases:
        horizon.warnings.append("INCLUDES_UNVERIFIED_ALIASES")
    champions, pockets = defaultdict(_Practice), defaultdict(_Practice)
    pros = defaultdict(set)
    fields = ("pro_player_id", "player_name", "team_id", "league", "role", "champion_id", "link_status",
              "verified_at_utc", "verification_source")
    for row in rows:
        played = datetime.fromisoformat(row["played_at_utc"])
        recent = reference - played < timedelta(days=7)
        cid = row["champion_id"]
        pros[cid].add(row["pro_player_id"])
        identity = tuple(row[k] for k in fields)
        items, runes = json.loads(row["items_json"]), json.loads(row["runes_json"])
        for group in (champions[cid], pockets[identity]):
            group.add(row, played, recent, items, runes)

    ranked, alerts = [], []
    for cid, group in champions.items():
        ranked.append(dict(**summary(cid, group.games, group.wins), **group.details(),
                           distinct_pros=len(pros[cid]), verified_games=group.verified,
                           unverified_alias_games=group.games-group.verified))
    for identity, group in pockets.items():
        if group.games >= 5 or group.recent >= 4:
            alerts.append(dict(**dict(zip(fields, identity)), **group.details(), games=group.games, wins=group.wins))
    ranked.sort(key=lambda r: (-r["games"], -r["last_7d_games"], r["champion_id"]))
    alerts.sort(key=lambda r: (-r["last_7d_games"], -r["games"], r["pro_player_id"], r["champion_id"], r["role"]))
    return SoloqSignalsResponse(
        configured=digest is not None, source_cohort="PRO_PLAYER_SOLOQ", evidence_basis="SOLOQ_EARLY_SIGNAL",
        riot_product_registration_status="NOT_VERIFIED_PRODUCTION_KEY_REQUIRED",
        cohort_exclusion_policy="TIER1_MAJOR_ONLY", admitted_leagues=list(LEAGUES), selected_cohort=query.league,
        excluded_scope="NON_TIER1_AND_ACADEMY_EXCLUDED", include_unverified_aliases=query.include_unverified_aliases,
        tracked_verified_accounts=tracked.get("VERIFIED_PRO_ACCOUNT", 0),
        tracked_unverified_accounts=tracked.get("UNVERIFIED_ALIAS", 0),
        excluded_unverified_alias_games=excluded["UNVERIFIED_ALIAS"], excluded_retired_games=excluded["RETIRED"],
        total_soloq_games=sum(g.games for g in champions.values()), sqlite_sha256=digest, synthetic=synthetic,
        as_of_reference_utc=reference.isoformat().replace("+00:00", "Z") if reference else None,
        horizon=horizon, champions=ranked[:query.limit], pocket_pick_alerts=alerts[:query.limit])


def _resolve_champion_filter(db, raw: str | None) -> str | None:
    if raw is None:
        return None
    cleaned = raw.strip()
    if not cleaned:
        return None
    exact = db.execute(
        "SELECT champion_id FROM kb_champion_structural WHERE champion_id=? LIMIT 1", (cleaned,)
    ).fetchone()
    if exact:
        return exact["champion_id"]
    from .champion_names import champion_key
    key = champion_key(cleaned)
    if not key:
        return cleaned
    for sql in ("SELECT champion_id FROM kb_champion_structural",
                "SELECT DISTINCT champion_id FROM kb_pro_draft_actions WHERE champion_id IS NOT NULL"):
        matches = {row["champion_id"] for row in db.execute(sql) if champion_key(row["champion_id"]) == key}
        if matches:
            return next(iter(matches)) if len(matches) == 1 else cleaned
    return cleaned


def _ordered_comp(picks_by_role: list[tuple[str | None, str]]) -> list[str]:
    return [cid for _, cid in sorted(picks_by_role, key=lambda item: (_ROLE_ORDER.get(item[0] or "", 99), item[1]))]


def _match_compositions(db, match_ids: set[str]) -> dict[str, dict[str, list[str]]]:
    if not match_ids:
        return {}
    marks = ",".join("?" for _ in match_ids)
    grouped: dict[str, dict[str, list[tuple[str | None, str]]]] = defaultdict(lambda: {"BLUE": [], "RED": []})
    for row in db.execute(
        f"SELECT match_id, side, role, champion_id FROM kb_pro_draft_actions "
        f"WHERE action_type='PICK' AND match_id IN ({marks})",
        sorted(match_ids),
    ):
        grouped[row["match_id"]][row["side"]].append((row["role"], row["champion_id"]))
    return {
        mid: {side: _ordered_comp(picks) for side, picks in sides.items()}
        for mid, sides in grouped.items()
    }


def _matchups_1v1(db, where, params, lane, champ_filter, opp_filter, limit):
    where_m = where + " AND role_a=? AND role_enemy=?"
    params_m = [*params, lane, lane]
    if champ_filter:
        where_m += " AND champ_a=?"
        params_m.append(champ_filter)
    if opp_filter:
        where_m += " AND champ_enemy=?"
        params_m.append(opp_filter)
    rows = db.execute(
        f"SELECT champ_a, champ_enemy, {TOTALS} FROM kb_pairwise_matchup "
        f"WHERE {where_m} GROUP BY champ_a, champ_enemy "
        f"ORDER BY sum(games) DESC, sum(wins) DESC, champ_a, champ_enemy LIMIT ?",
        [*params_m, limit],
    ).fetchall()
    if not rows:
        return []
    wanted = {(r["champ_a"], r["champ_enemy"]) for r in rows}
    ally_ids = sorted({a for a, _ in wanted})
    enemy_ids = sorted({e for _, e in wanted})
    a_marks = ",".join("?" for _ in ally_ids)
    e_marks = ",".join("?" for _ in enemy_ids)
    sample_rows = db.execute(
        f"""
        SELECT m.match_id, m.league, m.patch_id, m.game_date_utc, m.blue_team, m.red_team, m.winner_side,
               a.champion_id AS ally_cid, a.side AS ally_side, a.lane_delta_15m AS ally_delta,
               b.champion_id AS enemy_cid
        FROM kb_pro_matches m
        JOIN kb_pro_draft_actions a ON a.match_id = m.match_id AND a.action_type='PICK' AND a.role=?
        JOIN kb_pro_draft_actions b ON b.match_id = m.match_id AND b.action_type='PICK' AND b.role=? AND a.side != b.side
        WHERE {where} AND a.champion_id IN ({a_marks}) AND b.champion_id IN ({e_marks})
        ORDER BY m.game_date_utc DESC, m.match_id DESC
        """,
        [lane, lane, *params, *ally_ids, *enemy_ids],
    ).fetchall()
    samples_by_pair: dict[tuple[str, str], list[sqlite3.Row]] = defaultdict(list)
    sample_match_ids: set[str] = set()
    for srow in sample_rows:
        pair_key = (srow["ally_cid"], srow["enemy_cid"])
        if pair_key not in wanted or len(samples_by_pair[pair_key]) >= 5:
            continue
        samples_by_pair[pair_key].append(srow)
        sample_match_ids.add(srow["match_id"])
    comps = _match_compositions(db, sample_match_ids)
    entries = []
    for row in rows:
        pair_key = (row["champ_a"], row["champ_enemy"])
        stats = summary(row["champ_a"], row["games"], row["wins"])
        samples = []
        for srow in samples_by_pair.get(pair_key, []):
            ally_side = srow["ally_side"]
            enemy_side = "RED" if ally_side == "BLUE" else "BLUE"
            comp = comps.get(srow["match_id"], {"BLUE": [], "RED": []})
            samples.append(KbMatchupSampleMatch(
                match_id=srow["match_id"],
                league=srow["league"],
                patch_id=srow["patch_id"],
                game_date_utc=srow["game_date_utc"],
                blue_team=srow["blue_team"],
                red_team=srow["red_team"],
                ally_side=ally_side,
                win=(ally_side == srow["winner_side"]),
                lane_delta_15m=srow["ally_delta"],
                ally_comp=comp.get(ally_side, []),
                enemy_comp=comp.get(enemy_side, []),
            ))
        entries.append(dict(
            ally_champions=[row["champ_a"]],
            enemy_champions=[row["champ_enemy"]],
            games=stats["games"],
            wins=stats["wins"],
            prior_weight_m=stats["prior_weight_m"],
            shrunk_win_rate=stats["shrunk_win_rate"],
            wilson_95=stats["wilson_95"],
            sparse_support=stats["sparse_support"],
            lane_delta_15m_avg=row["lane_delta_15m_avg"],
            lane_delta_15m_n=row["lane_delta_15m_n"],
            sample_matches=samples,
        ))
    return entries


def _duo_matches(pair, filters):
    first, partner = filters
    if partner is None:
        return first is None or first in pair
    return (first is None or first == pair[0]) and partner == pair[1]


def _matchups_2v2(db, where, params, duo_roles, champ_filter, opp_filter, limit):
    role1, role2 = duo_roles
    matches = db.execute(
        f"SELECT match_id, league, patch_id, game_date_utc, blue_team, red_team, winner_side "
        f"FROM kb_pro_matches WHERE {where} ORDER BY game_date_utc DESC, match_id DESC",
        params,
    ).fetchall()
    if not matches:
        return []
    picks_by_match: dict[str, dict[str, dict[str, tuple[str, float | None]]]] = defaultdict(
        lambda: {"BLUE": {}, "RED": {}}
    )
    comps_by_match: dict[str, dict[str, list[tuple[str | None, str]]]] = defaultdict(
        lambda: {"BLUE": [], "RED": []}
    )
    for row in db.execute(
        f"""
        SELECT d.match_id, d.side, d.role, d.champion_id, d.lane_delta_15m
        FROM kb_pro_draft_actions d
        JOIN kb_pro_matches m ON m.match_id = d.match_id
        WHERE {where} AND d.action_type='PICK'
        """,
        params,
    ):
        comps_by_match[row["match_id"]][row["side"]].append((row["role"], row["champion_id"]))
        if row["role"]:
            picks_by_match[row["match_id"]][row["side"]][row["role"]] = (
                row["champion_id"], row["lane_delta_15m"]
            )
    agg: dict[tuple[tuple[str, str], tuple[str, str]], dict] = {}
    for m in matches:
        mid = m["match_id"]
        sides = picks_by_match.get(mid)
        if not sides:
            continue
        for ally_side, enemy_side in (("BLUE", "RED"), ("RED", "BLUE")):
            a_roles = sides[ally_side]
            e_roles = sides[enemy_side]
            if role1 not in a_roles or role2 not in a_roles or role1 not in e_roles or role2 not in e_roles:
                continue
            a1, d1 = a_roles[role1]
            a2, d2 = a_roles[role2]
            e1, _ = e_roles[role1]
            e2, _ = e_roles[role2]
            ally_pair = (a1, a2)
            enemy_pair = (e1, e2)
            if not _duo_matches(ally_pair, champ_filter) or not _duo_matches(enemy_pair, opp_filter):
                continue
            key = (ally_pair, enemy_pair)
            bucket = agg.get(key)
            if bucket is None:
                bucket = {"games": 0, "wins": 0, "delta_sum": 0.0, "delta_n": 0, "samples": []}
                agg[key] = bucket
            bucket["games"] += 1
            won = ally_side == m["winner_side"]
            bucket["wins"] += int(won)
            observed = [d for d in (d1, d2) if d is not None]
            pair_delta = sum(observed) / len(observed) if observed else None
            if pair_delta is not None:
                bucket["delta_sum"] += pair_delta
                bucket["delta_n"] += 1
            if len(bucket["samples"]) < 5:
                comp = comps_by_match[mid]
                bucket["samples"].append(KbMatchupSampleMatch(
                    match_id=mid,
                    league=m["league"],
                    patch_id=m["patch_id"],
                    game_date_utc=m["game_date_utc"],
                    blue_team=m["blue_team"],
                    red_team=m["red_team"],
                    ally_side=ally_side,
                    win=won,
                    lane_delta_15m=pair_delta,
                    ally_comp=_ordered_comp(comp[ally_side]),
                    enemy_comp=_ordered_comp(comp[enemy_side]),
                ))
    ordered = sorted(
        agg.items(),
        key=lambda item: (-item[1]["games"], -item[1]["wins"], item[0][0], item[0][1]),
    )[:limit]
    entries = []
    for (ally_pair, enemy_pair), bucket in ordered:
        stats = summary(ally_pair[0], bucket["games"], bucket["wins"])
        delta_n = bucket["delta_n"]
        entries.append(dict(
            ally_champions=list(ally_pair),
            enemy_champions=list(enemy_pair),
            games=stats["games"],
            wins=stats["wins"],
            prior_weight_m=stats["prior_weight_m"],
            shrunk_win_rate=stats["shrunk_win_rate"],
            wilson_95=stats["wilson_95"],
            sparse_support=stats["sparse_support"],
            lane_delta_15m_avg=(bucket["delta_sum"] / delta_n) if delta_n else None,
            lane_delta_15m_n=delta_n,
            sample_matches=bucket["samples"],
        ))
    return entries


def _soloq_reference_map(db, limits, league, champ_ids: set[str]) -> dict[str, KbMatchupSoloqReference]:
    if not champ_ids:
        return {}
    tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if not {"kb_pro_player_accounts", "kb_pro_soloq_matches"}.issubset(tables):
        return {}
    _, _, low, high = limits
    marks = ",".join("?" for _ in champ_ids)
    where = [
        "a.link_status = 'VERIFIED_PRO_ACCOUNT'",
        "(m.patch_major, m.patch_minor) >= (?,?)",
        "(m.patch_major, m.patch_minor) <= (?,?)",
        "(a.verified_at_utc IS NULL OR rtrim(a.verified_at_utc,'Z') <= rtrim(m.played_at_utc,'Z'))",
        f"m.champion_id IN ({marks})",
    ]
    params: list = [*low, *high, *sorted(champ_ids)]
    if league != "ALL_TIER1":
        where.append("a.league = ?")
        params.append(league)
    counts: dict[str, int] = Counter()
    items: dict[str, Counter] = defaultdict(Counter)
    runes: dict[str, Counter] = defaultdict(Counter)
    for row in db.execute(
        f"""
        SELECT m.champion_id, m.items_json, m.runes_json
        FROM kb_pro_soloq_matches m
        JOIN kb_pro_player_accounts a USING(pro_player_id)
        WHERE {' AND '.join(where)}
        """,
        params,
    ):
        cid = row["champion_id"]
        counts[cid] += 1
        items[cid].update(json.loads(row["items_json"]))
        runes[cid].update(json.loads(row["runes_json"]))
    return {
        cid: KbMatchupSoloqReference(
            champion_id=cid,
            games=counts[cid],
            top_items=sorted(items[cid], key=lambda k: (-items[cid][k], k))[:5],
            top_runes=sorted(runes[cid], key=lambda k: (-runes[cid][k], k))[:5],
        )
        for cid in counts
    }
