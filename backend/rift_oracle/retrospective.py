"""Local retrospective sessions persist cursor receipts only. Frames stay in memory."""
from uuid import uuid4

from fastapi import APIRouter, Request

from .adapters.grid.coaching import CoachingScenario
from .auth import StaffAuthenticator, StaffPrincipal, require_operation, require_team_access
from .domain import DomainError, digest
from .http_models import CreateWorkspaceRequest, RetrospectiveSeek, RetrospectiveView
from .store import Store


def observer_routes(
    store: Store,
    scenario: CoachingScenario | None,
    unavailable_reason: str,
    authenticator: StaffAuthenticator | None = None,
):
    auth = authenticator or StaffAuthenticator.local_loopback()
    router = APIRouter(prefix="/v1/retrospective/sessions")

    def frame_identity(frame):
        fields = {"dragon_observation"} if frame.dragon_observation is None else set()
        return frame.model_dump(exclude=fields)

    admission = digest([scenario.revision, scenario.file_sha256, [frame_identity(f) for f in scenario.frames]]) if scenario else None

    def available():
        if scenario is None:
            raise DomainError("SCENARIO_UNAVAILABLE", unavailable_reason, 503,
                              "Open the local retrospective using the documented startup command.")

    def view(session, version, generation, cursor):
        frame = scenario.frames[cursor]
        return RetrospectiveView(schema_version="1.0", session_id=session, version=version, generation=generation,
            cursor=cursor, checkpoint_count=len(scenario.frames), source_revision=scenario.revision,
            source_file_sha256=scenario.file_sha256, perspective="RETROSPECTIVE_OBSERVER", team_visibility="UNVERIFIED",
            availability="VIRTUAL_FILE_ORDER", official_pool="ABSTAIN_RULES_AND_UNIVERSE_UNVERIFIED",
            context_hash=digest([scenario.revision, scenario.file_sha256, session, version, generation, frame_identity(frame)]),
            frame=frame)

    def session_row(db, session, principal: StaffPrincipal, *, lock=False):
        query = "SELECT admission, owner_team_id FROM rift_observer_sessions WHERE id=%s"
        row = db.execute(query + (" FOR UPDATE" if lock else ""), (session,)).fetchone()
        if not row:
            raise DomainError("NOT_FOUND", "Observer session does not exist.", 404)
        require_team_access(principal, row[1])
        if row[0] != admission:
            raise DomainError("SOURCE_CHANGED", "This session belongs to a different scenario revision.", 409,
                              "Start a new retrospective session.")

    def latest(db, session):
        row = db.execute("SELECT version,generation,cursor FROM rift_observer_commands WHERE session_id=%s "
                         "ORDER BY version DESC LIMIT 1", (session,)).fetchone()
        return view(session, *(row or (0, 0, 0)))

    @router.post("", response_model=RetrospectiveView, status_code=201)
    def start(body: CreateWorkspaceRequest, request: Request):
        principal = auth.require_principal(request)
        require_operation(principal, "workspace.retrospective_write")
        available()
        owner_team_id = principal.team_id if principal.auth_mode != "LOCAL_LOOPBACK" else None
        with store.connect() as db:
            row = db.execute(
                "INSERT INTO rift_observer_sessions (id,admission,creation_key,owner_team_id,actor_id) "
                "VALUES (%s,%s,%s,%s,%s) "
                "ON CONFLICT (admission, COALESCE(owner_team_id, ''), creation_key) "
                "DO UPDATE SET creation_key=EXCLUDED.creation_key "
                "RETURNING id",
                (uuid4().hex, admission, body.idempotency_key, owner_team_id, principal.actor_id),
            ).fetchone()
            return view(row[0], 0, 0, 0)

    @router.get("/{session}", response_model=RetrospectiveView)
    def read(session: str, request: Request):
        principal = auth.require_principal(request)
        require_operation(principal, "workspace.read")
        available()
        with store.connect() as db:
            session_row(db, session, principal)
            return latest(db, session)

    @router.post("/{session}", response_model=RetrospectiveView)
    def seek(session: str, body: RetrospectiveSeek, request: Request):
        principal = auth.require_principal(request)
        require_operation(principal, "workspace.retrospective_write")
        available()
        with store.connect() as db:
            session_row(db, session, principal, lock=True)
            prior = db.execute("SELECT version,generation,cursor,request_hash FROM rift_observer_commands "
                               "WHERE session_id=%s AND command_key=%s", (session, body.idempotency_key)).fetchone()
            fingerprint = digest(body.model_dump())
            if prior:
                if prior[3] != fingerprint:
                    raise DomainError("IDEMPOTENCY_CONFLICT", "This key already identifies another command.", 409)
                return view(session, *prior[:3])
            current = latest(db, session)
            if body.expected_version != current.version or body.context_hash != current.context_hash:
                raise DomainError("STALE_CONTEXT", "The observer cursor changed. Refresh this session.", 409)
            if body.cursor >= len(scenario.frames):
                raise DomainError("INVALID_CUTOFF", "Choose a checkpoint within this scenario.")
            version = current.version + 1
            generation = current.generation + int(body.cursor < current.cursor or body.command == "reset")
            db.execute("INSERT INTO rift_observer_commands "
                       "(session_id,version,generation,cursor,command_key,request_hash,actor_id) "
                       "VALUES (%s,%s,%s,%s,%s,%s,%s)",
                       (session, version, generation, body.cursor, body.idempotency_key, fingerprint, principal.actor_id))
            return view(session, version, generation, body.cursor)
    return router
