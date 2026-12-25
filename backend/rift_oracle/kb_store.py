"""Deterministic offline materialization. No HTTP code opens a writer."""
from collections import Counter, defaultdict
from collections.abc import Iterable
from contextlib import closing
from hashlib import file_digest
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

from .adapters.kb.ddragon_structural import Catalog
from .adapters.kb.models import KbSourceAdapter, LEAGUES, ROLES, Quarantine, classify_prefix
from .patch_regimes import parse_patch_version

ROOT = Path(__file__).resolve().parents[2]
PATCH = "patch_id TEXT NOT NULL, patch_major INTEGER NOT NULL, patch_minor INTEGER NOT NULL"
SCOPE = f"{PATCH}, era_id TEXT NOT NULL, league TEXT NOT NULL CHECK (league IN {LEAGUES})"
SCHEMA = f"""
PRAGMA page_size=4096;
PRAGMA journal_mode=DELETE;
PRAGMA foreign_keys=ON;
PRAGMA temp_store=MEMORY;
CREATE TABLE kb_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
INSERT INTO kb_meta VALUES ('schema','tier1-v1');
CREATE TABLE kb_pro_matches (
    match_id TEXT PRIMARY KEY, {SCOPE}, provider TEXT NOT NULL, license_tag TEXT NOT NULL,
    game_date_utc TEXT NOT NULL, released_at_utc TEXT, blue_team TEXT, red_team TEXT,
    source_patch TEXT NOT NULL, winner_side TEXT NOT NULL CHECK(winner_side IN ('BLUE','RED'))
);
CREATE INDEX kb_leagues ON kb_pro_matches(league, patch_major, patch_minor, license_tag);
CREATE TABLE kb_pro_draft_actions (
    match_id TEXT REFERENCES kb_pro_matches, step_order INTEGER, action_type TEXT NOT NULL,
    side TEXT NOT NULL, champion_id TEXT NOT NULL, role TEXT, blind_status TEXT,
    prefix_role TEXT, side_slot INTEGER, fearless_game_no INTEGER, lane_delta_15m REAL, PRIMARY KEY(match_id, champion_id)
);
CREATE TABLE kb_champion_structural (
    {PATCH}, champion_id TEXT, ddragon_build TEXT NOT NULL,
    damage_ad_pct INTEGER, damage_ap_pct INTEGER, engage_score REAL, disengage_score REAL,
    range_band TEXT, waveclear_band TEXT, scaling_profile TEXT, tags_json TEXT,
    profile_basis TEXT DEFAULT 'DDRAGON_DETERMINISTIC_STRUCTURAL', PRIMARY KEY(patch_id, champion_id)
);
CREATE INDEX kb_edition ON kb_champion_structural(patch_major, patch_minor, champion_id);
CREATE TABLE kb_quarantined_records (provider TEXT NOT NULL, reason TEXT NOT NULL);
CREATE TABLE kb_champion_summary (
    {SCOPE}, champion_id TEXT, role TEXT, games INTEGER, wins INTEGER, bans INTEGER,
    blind_picks INTEGER, response_picks INTEGER, lane_delta_15m_avg REAL, lane_delta_15m_n INTEGER
);
CREATE INDEX kb_cohort ON kb_champion_summary(league, patch_major, patch_minor, role);
CREATE INDEX kb_range ON kb_champion_summary(patch_major, patch_minor);
"""
SUMMARY = """
INSERT INTO kb_champion_summary
SELECT patch_id, patch_major, patch_minor, era_id, league, champion_id, role,
       sum(action_type='PICK'), sum(action_type='PICK' AND side=winner_side), sum(action_type='BAN'),
       sum(blind_status IS 'BLIND'), sum(blind_status IS 'RESPONSE'), avg(lane_delta_15m), count(lane_delta_15m)
FROM kb_pro_matches JOIN kb_pro_draft_actions USING(match_id)
GROUP BY patch_major, patch_minor, league, champion_id, role;
"""


def precompute(db):
    db.executescript(SUMMARY)
    for kind, other, op in (("synergy", "b", "="), ("matchup", "enemy", "!=")):
        # Lane gold measures the focal player's lane only against their direct counterpart.
        delta = "CASE WHEN a.role=b.role THEN a.lane_delta_15m END" if kind == "matchup" else "NULL"
        db.executescript(f"""
            CREATE TABLE kb_pairwise_{kind} (
                {SCOPE}, champ_a TEXT, role_a TEXT, champ_{other} TEXT, role_{other} TEXT,
                games INTEGER, wins INTEGER, lane_delta_15m_avg REAL, lane_delta_15m_n INTEGER
            );
            INSERT INTO kb_pairwise_{kind}
            SELECT patch_id, patch_major, patch_minor, era_id, league,
                   a.champion_id, a.role, b.champion_id, b.role,
                   count(*), sum(a.side=winner_side), avg({delta}), count({delta})
            FROM kb_pro_matches m
            JOIN kb_pro_draft_actions a ON a.match_id=m.match_id
            JOIN kb_pro_draft_actions b ON b.match_id=m.match_id
            WHERE a.action_type='PICK' AND b.action_type='PICK'
                AND a.side {op} b.side AND a.champion_id != b.champion_id
            GROUP BY patch_major, patch_minor, league, a.champion_id, a.role, b.champion_id, b.role;
            CREATE INDEX kb_{kind}_lookup ON kb_pairwise_{kind}(champ_a, league, patch_major, patch_minor, role_a);
            CREATE INDEX kb_{kind}_range ON kb_pairwise_{kind}(champ_a, patch_major, patch_minor);
        """)
    db.execute("ANALYZE")


def populate(db, catalog, adapters, synthetic):
    db.executescript(SCHEMA)
    db.execute("INSERT INTO kb_meta VALUES ('synthetic',?)", (json.dumps(synthetic),))
    for (patch, cid), profile in sorted(catalog.profiles.items()):
        db.execute("""INSERT INTO kb_champion_structural VALUES
                   (?,?,?,?,?,?,?,?,?,?,?,?,?,'DDRAGON_DETERMINISTIC_STRUCTURAL')""",
                   (patch, *parse_patch_version(patch), cid, catalog.builds[patch], *profile))
    matches = {}
    excluded = []
    for adapter in adapters:
        for item in adapter.records(catalog):
            if isinstance(item, Quarantine):
                excluded.append((item.provider, item.reason))
            elif item.match_id in matches:
                if matches[item.match_id] != item:
                    raise ValueError("Conflicting source match identity")
                excluded.append((item.provider, "DUPLICATE_MATCH"))
            else:
                matches[item.match_id] = item
    # Provider IDs cannot establish a cross-source join. Withhold ambiguous overlaps
    # rather than double counting or choosing a winner by adapter iteration order.
    candidates = defaultdict(list)
    for match in matches.values():
        picks = tuple(sorted(a.champion_id for a in match.actions if a.role))
        candidates[match.league, match.patch_id, match.game_date[:10], picks].append(match)
    for group in candidates.values():
        if len({m.provider for m in group}) > 1:
            for match in group:
                del matches[match.match_id]
                excluded.append((match.provider, "AMBIGUOUS_PROVIDER_OVERLAP"))
    db.executemany("INSERT INTO kb_quarantined_records VALUES (?,?)", sorted(excluded))
    excluded_counts = Counter(excluded)
    for key, match in sorted(matches.items()):
        major, minor = parse_patch_version(match.patch_id)
        era = f"20{major}-S1" if major >= 25 else f"S{major}-S1"
        db.execute("INSERT INTO kb_pro_matches VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   (key, match.patch_id, major, minor, era, match.league, match.provider, match.license_tag,
                    match.game_date, match.released, *match.teams, match.source_patch, match.winner_side))
        statuses = classify_prefix(match.actions)
        db.executemany("INSERT INTO kb_pro_draft_actions VALUES (?,?,?,?,?,?,?,?,?,?,?)", [
            (key, a.turn, "PICK" if a.role else "BAN", a.side, a.champion_id, a.role,
             statuses.get(a.champion_id), a.prefix_role, a.side_slot, match.game_no, a.gold) for a in match.actions
        ])
    precompute(db)
    return {
        "synthetic": synthetic,
        "total_matches": len(matches),
        "quarantined": len(excluded),
        "quarantined_by_reason": {
            f"{provider}:{reason}": count
            for (provider, reason), count in sorted(excluded_counts.items())
        },
        "ddragon_builds": catalog.builds,
    }


def populate_soloq(db, catalog, adapter):
    accounts, games, rejected = adapter.records(catalog)
    db.executescript(f"""
        CREATE TABLE kb_pro_player_accounts (
            pro_player_id TEXT PRIMARY KEY NOT NULL, player_name TEXT NOT NULL, team_id TEXT NOT NULL,
            league TEXT NOT NULL CHECK (league IN {LEAGUES}), role TEXT NOT NULL CHECK (role IN {ROLES}),
            provider_puuid TEXT NOT NULL UNIQUE, region TEXT NOT NULL,
            link_status TEXT NOT NULL CHECK (link_status IN ('VERIFIED_PRO_ACCOUNT','UNVERIFIED_ALIAS','RETIRED')),
            verified_at_utc TEXT, verification_source TEXT NOT NULL,
            CHECK (link_status != 'VERIFIED_PRO_ACCOUNT' OR verified_at_utc IS NOT NULL)
        );
        CREATE TABLE kb_pro_soloq_matches (
            match_id TEXT NOT NULL, pro_player_id TEXT NOT NULL REFERENCES kb_pro_player_accounts,
            {SCOPE}, played_at_utc TEXT NOT NULL, champion_id TEXT NOT NULL,
            role TEXT NOT NULL CHECK (role IN {ROLES}), win INTEGER NOT NULL CHECK (win IN (0,1)),
            items_json TEXT NOT NULL, runes_json TEXT NOT NULL, queue_id INTEGER NOT NULL CHECK (queue_id=420),
            PRIMARY KEY(match_id,pro_player_id)
        );
        CREATE INDEX kb_practice ON kb_pro_soloq_matches(league,patch_major,patch_minor,champion_id);
        CREATE INDEX kb_player ON kb_pro_soloq_matches(pro_player_id,patch_major,patch_minor);
    """)
    db.executemany("INSERT INTO kb_pro_player_accounts VALUES (?,?,?,?,?,?,?,?,?,?)", accounts)
    for key, (patch, *values) in games:
        major, minor = parse_patch_version(patch)
        era = f"20{major}-S1" if major >= 25 else f"S{major}-S1"
        db.execute("INSERT INTO kb_pro_soloq_matches VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,420)",
                   (*key, patch, major, minor, era, *values))
    db.executemany("INSERT INTO kb_quarantined_records VALUES ('PRO_PLAYER_SOLOQ',?)", [(r,) for r in rejected])
    return dict(soloq_accounts=len(accounts), soloq_games=len(games), soloq_quarantined=len(rejected))


def build_kb(output: Path, catalog: Catalog, adapters: Iterable[KbSourceAdapter], *, synthetic=False, soloq=None):
    if output.is_symlink() or Path(str(output) + ".sha256.json").is_symlink():
        raise ValueError("Refusing to replace a symlink")
    target = output.resolve()
    receipt_path = Path(str(target) + ".sha256.json")
    if receipt_path.is_symlink():
        raise ValueError("Refusing to replace a symlink")
    if target.is_relative_to(ROOT):
        raise ValueError("KB output must be outside the repository")
    mask = os.umask(0o077)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=target.parent) as temp:
            db_path = Path(temp) / "store"
            with closing(sqlite3.connect(db_path)) as db, db:
                receipt = populate(db, catalog, adapters, synthetic)
                if soloq is not None:
                    receipt.update(populate_soloq(db, catalog, soloq))
            with db_path.open("rb") as handle:
                receipt["sqlite_sha256"] = file_digest(handle, "sha256").hexdigest()
            sidecar = Path(temp) / "receipt"
            sidecar.write_text(json.dumps(receipt, sort_keys=True, indent=2) + "\n")
            for path in (db_path, sidecar):
                path.chmod(0o600)
            os.replace(db_path, target)
            os.replace(sidecar, receipt_path)
            return receipt
    finally:
        os.umask(mask)
