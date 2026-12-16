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
from .kb_models import LEAGUES, KbChampionRelationsResponse, KbChampionsResponse, KbHorizon, KbQuery, KbStatusResponse
from .patch_regimes import canonical_patch, evaluate_patch_horizon, parse_patch_version

TOTALS = """
    sum(games) games, sum(wins) wins, sum(lane_delta_15m_n) lane_delta_15m_n,
    sum(lane_delta_15m_avg * lane_delta_15m_n) / nullif(sum(lane_delta_15m_n),0) lane_delta_15m_avg
"""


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
    def __init__(self, path: Path | None):
        self.path = path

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
            return KbStatusResponse(**meta, configured=True, available_patches=patches,
                                    structural_champions_count=n, active_reset_patch=reset)

    def champions(self, query: KbQuery, reset):
        limits = bounds(query, reset)
        with self.read() as (db, digest):
            meta, where, params = window(db, query, reset, limits, digest)
            structural = profiles(db, limits)
            if query.role != "ALL":
                where += " AND (role=? OR role IS NULL)"
                params.append(query.role)
            total = meta["total_matches"]
            rows = {r["champion_id"]: r for r in db.execute(f"""
                SELECT champion_id, {TOTALS}, sum(bans) bans, sum(blind_picks) blind, sum(response_picks) responses
                FROM kb_champion_summary WHERE {where} GROUP BY champion_id
                HAVING sum(games)>0 OR ?='ALL'
                ORDER BY sum(games) DESC, sum(bans) DESC, champion_id LIMIT ?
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

    def relations(self, cid: str, query: KbQuery, reset):
        limits = bounds(query, reset)
        with self.read() as (db, digest):
            meta, where, params = window(db, query, reset, limits, digest)
            if query.role != "ALL":
                where += " AND role_a=?"
                params.append(query.role)

            def pairs(kind, other):
                rows = db.execute(f"""SELECT champ_{other} cid, role_{other} role, {TOTALS}
                    FROM kb_pairwise_{kind} WHERE champ_a=? AND {where}
                    GROUP BY champ_{other},role_{other} ORDER BY sum(games) DESC,cid,role LIMIT ?""",
                    [cid,*params,query.limit])
                return [dict(**record(r["cid"], r), role=r["role"]) for r in rows]

            return KbChampionRelationsResponse(**meta, champion_id=cid,
                structural_profile=profiles(db, limits, cid).get(cid),
                synergies=pairs("synergy","b"), matchups=pairs("matchup","enemy"))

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
