"""Historical club records. Partition every statement by authentication mode and team."""
from collections import Counter
from datetime import UTC
from uuid import uuid4

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from .auth import require_operation
from .domain import DomainError
from .kb_service import bounds, patch_horizon, summary
from .patch_regimes import parse_patch_version
from .scrim_models import ScrimMetadata
from .scrim_parser import parse_scrim

SCOPE = dict(source_cohort="PRIVATE_CLUB_SCRIM", visibility="TEAM_PRIVATE",
             live_scrim_telemetry_status="SCRIM_FEED_NOT_PROVISIONED")


def _team(actor, *, write=False):
    team = "local-team" if actor.auth_mode == "LOCAL_LOOPBACK" else actor.team_id
    if write:
        if not team:
            raise DomainError("FORBIDDEN_TEAM", "Select a team to manage scrims.", 403)
        require_operation(actor, "workspace.assess")
    return team


class ScrimStore:
    def __init__(self, store):
        self.store = store

    def add(self, actor, body):
        team = _team(actor, write=True)
        row = ScrimMetadata(**SCOPE, scrim_id=uuid4().hex, owner_team_id=team,
                            source_format=body.source_format, ally_side=body.ally_side,
                            opponent_label=body.opponent_label, note=body.note,
                            ingested_by_user_id=actor.actor_id, author_display_name=actor.display_name,
                            **parse_scrim(body))
        with self.store.connect() as db:
            result = db.execute("""
                INSERT INTO rift_scrim_match_metadata
                    (auth_mode,owner_team_id,scrim_id,source_format,ally_side,opponent_label,note,
                     patch_id,played_at_utc,duration_s,outcome,ally_picks_json,enemy_picks_json,
                     file_sha256,ingested_by_user_id,author_display_name)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                ON CONFLICT (auth_mode,owner_team_id,file_sha256) DO NOTHING
            """, (actor.auth_mode,team,row.scrim_id,row.source_format,row.ally_side,row.opponent_label,row.note,
                  row.patch_id,row.played_at_utc,row.duration_s,row.outcome,
                  Jsonb([p.model_dump() for p in row.ally_picks]),Jsonb([p.model_dump() for p in row.enemy_picks]),
                  row.file_sha256,row.ingested_by_user_id,row.author_display_name))
            if not result.rowcount:
                raise DomainError("DUPLICATE_SCRIM", "This team already imported that metadata.", 409)
        return row

    def delete(self, actor, scrim_id):
        team = _team(actor, write=True)
        with self.store.connect() as db:
            result = db.execute("""DELETE FROM rift_scrim_match_metadata
                WHERE auth_mode=%s AND owner_team_id=%s AND scrim_id=%s""", (actor.auth_mode,team,scrim_id))
            if not result.rowcount:
                raise DomainError("FORBIDDEN_TEAM", "No such scrim in the selected team.", 403)
        return dict(**SCOPE,scrim_id=scrim_id,deleted=True)

    def list(self, actor, query, reset):
        team = _team(actor)
        limits = bounds(query, reset)
        patches, games, wins = Counter(), Counter(), Counter()
        scrims = []
        if team:
            with self.store.connect() as db, db.cursor(row_factory=dict_row) as cursor:
                for row in cursor.execute("""
                    SELECT owner_team_id,scrim_id,source_format,ally_side,opponent_label,note,patch_id,
                        played_at_utc,duration_s,outcome,ally_picks_json AS ally_picks,enemy_picks_json AS enemy_picks,
                        file_sha256,ingested_by_user_id,author_display_name
                    FROM rift_scrim_match_metadata WHERE auth_mode=%s AND owner_team_id=%s
                    ORDER BY played_at_utc DESC NULLS LAST,ingested_at_utc DESC,scrim_id
                """, (actor.auth_mode,team)):
                    version = parse_patch_version(row["patch_id"])
                    if version > limits[3]:
                        continue
                    patches[row["patch_id"]] += 1
                    if version < limits[2]:
                        continue
                    if played := row["played_at_utc"]:
                        row["played_at_utc"] = played.astimezone(UTC).isoformat().replace("+00:00", "Z")
                    scrims.append(dict(**SCOPE, **row))
                    for pick in row["ally_picks"]:
                        cid = pick["champion_id"]
                        games[cid] += 1
                        wins[cid] += int(row["outcome"] == "WIN")
        return dict(**SCOPE,owner_team_id=team,team_required=team is None,scrims=scrims,
                    horizon=patch_horizon(patches,reset,limits),
                    champion_summary=[summary(cid,games[cid],wins[cid]) for cid in sorted(games,key=lambda k:(-games[k],k))])
