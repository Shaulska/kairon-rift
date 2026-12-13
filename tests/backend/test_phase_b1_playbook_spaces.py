"""PA44 private iteration, explicit promotion and coach authority."""
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from fastapi.testclient import TestClient

from rift_oracle.app import create_app

BOOKS = "/v1/playbooks/blueprints"
BLUEPRINT = {
    "scope": "PERSONAL", "title": "Hold mid priority", "patch_id": "27.01",
    "league_cohort": "LCK", "win_condition": "Secure river vision.", "fallback_plan": "Reset through mid.",
    "ally_slots": [{"role": "TOP", "champion_id": "C07"}, {"role": "MIDDLE", "champion_id": "C21"}],
}
VERSION = {"expected_version": 1}


def workspace(client):
    response = client.post("/v1/workspaces", json={"schema_version": "1.0", "idempotency_key": uuid4().hex})
    assert response.status_code == 201
    return response.json()


def error(response, status, code):
    assert response.status_code == status and response.json()["error"]["code"] == code, response.text[:300]
    assert response.headers["cache-control"] == "no-store"


def propose(client, path, version, state):
    response = client.post(path+"/send-to-workspace", json={
        "workspace_id": state["workspace_id"], "expected_version": version,
        "context_ref": state["context_ref"], "expected_state_version": state["context"]["state_version"],
    })
    assert response.status_code == 200, response.text[:300]
    result = response.json()
    assert result["blueprint"]["linked_workspace_id"] == state["workspace_id"]
    assert result["blueprint"]["version"] == version+1
    updated = result["workspace"]
    assert updated["stage"] == "DRAFT" and updated["active_series_plan"] is None
    assert updated["plan"]["lifecycle"] == "PROPOSED" and updated["plan"]["activation"] is None
    intent = updated["assessment"]["intent"]
    assert intent["win_condition"] == BLUEPRINT["win_condition"] and intent["fallback"] == BLUEPRINT["fallback_plan"]
    assert (intent["required_pick"], intent["flexible_pick"]) == ("C07", "C21")


def test_accounts_pa44(postgres):
    roles = {"ann": "ANALYST", "ben": "COACH", "vic": "VIEWER"}
    password = "test account password"
    config = {
        "bootstrap_users": [dict(user_id=user, email=user+"@example.org", password=password) for user in roles],
        "bootstrap_memberships": [dict(user_id=user, team_id="alpha", role=role) for user, role in roles.items()]
                                 + [dict(user_id="ben", team_id="beta", role="COACH")],
    }
    app = create_app(postgres.get_uri(), accounts_auth=config)
    with TestClient(app) as client:
        def login(user):
            result = client.post("/v1/auth/login", json={"email": user+"@example.org", "password": password})
            assert result.status_code == 200
            return result.json()

        def switch(team):
            return client.post("/v1/auth/team-switch", json={"team_id": team})

        error(client.get(BOOKS), 401, "UNAUTHENTICATED")
        login("ann")
        error(switch("beta"), 403, "FORBIDDEN_TEAM")
        assert switch(None).json()["principal"]["role"] == "VIEWER"
        personal = client.post(BOOKS, json=BLUEPRINT).json()
        private = BOOKS+"/"+personal["blueprint_id"]
        error(client.post(private+"/publish", json=VERSION), 403, "FORBIDDEN_ROLE")
        assert switch("alpha").is_success
        team = client.post(private+"/publish", json=VERSION | {"approve": True}).json()
        shared = BOOKS+"/"+team["blueprint_id"]
        assert team["status"] == "PROPOSED" and team["author_user_id"] == "ann"
        assert team["source_blueprint_id"] == personal["blueprint_id"] and team["source_version"] == 1
        assert client.get(private).json() == personal
        for action in ("approve", "archive"):
            error(client.post(shared+"/"+action, json=VERSION), 403, "FORBIDDEN_ROLE")
        state = workspace(client)
        propose(client, shared, 1, state)
        assert len(login("ben")["memberships"]) == 2
        assert client.get(BOOKS+"?scope=PERSONAL").json()["blueprints"] == []
        error(client.get(private), 404, "NOT_FOUND")
        error(client.post(private+"/update", json=VERSION | {"title": "other"}), 404, "NOT_FOUND")
        error(client.post(shared+"/approve", json=VERSION), 409, "VERSION_CONFLICT")
        approved = client.post(shared+"/approve", json={"expected_version": 2}).json()
        assert approved["status"] == "APPROVED" and approved["author_user_id"] == "ann"
        assert switch("beta").is_success
        error(client.post(BOOKS, json=BLUEPRINT, headers={"X-Playbook-Team": "alpha"}), 401, "UNAUTHENTICATED")
        error(client.get(BOOKS, headers={"X-Playbook-Actor": "ann"}), 401, "UNAUTHENTICATED")
        error(client.get(shared), 403, "FORBIDDEN_TEAM")
        error(client.get("/v1/workspaces/"+state["workspace_id"]+"/snapshot"), 403, "FORBIDDEN_TEAM")
        beta = workspace(client)
        assert switch("alpha").is_success
        error(client.post(shared+"/send-to-workspace", json={
            "expected_version": 3, "workspace_id": beta["workspace_id"],
        }), 403, "FORBIDDEN_TEAM")
        assert client.get(shared).json() == approved
        login("vic")
        error(client.post(BOOKS, json=BLUEPRINT | {"scope": "TEAM"}), 403, "FORBIDDEN_ROLE")
        error(client.post(shared+"/send-to-workspace", json={
            "expected_version": 3, "workspace_id": state["workspace_id"],
        }), 403, "FORBIDDEN_ROLE")
        fork = client.post(shared+"/fork", json={"expected_version": 3}).json()
        assert fork["status"] == "DRAFT" and fork["owner_user_id"] == "vic" and fork["owner_team_id"] is None
        assert fork["source_version"] == 3 and fork["source_blueprint_id"] == team["blueprint_id"]
        login("ann")
        error(client.post(shared+"/update", json={"expected_version": 3, "title": "edit"}), 403, "FORBIDDEN_ROLE")
        login("ben")
        assert client.post(shared+"/archive", json={"expected_version": 3}).json()["status"] == "ARCHIVED"
        with app.state.store.connect() as db:
            db.execute("UPDATE rift_team_memberships SET role='VIEWER' WHERE user_id='ben' AND team_id='alpha'")
        error(client.get(BOOKS), 401, "UNAUTHENTICATED")


def test_loopback_pa44(client):
    error(client.post(BOOKS, json=BLUEPRINT | {"league_cohort": "CBLOL"}), 422, "INVALID_SCHEMA")
    record = client.post(BOOKS, json=BLUEPRINT).json()
    path = BOOKS+"/"+record["blueprint_id"]
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda title: client.post(path+"/update", json=VERSION | {"title": title}), ["A", "B"]))
    assert sorted(r.status_code for r in results) == [200, 409]
    team = client.post(path+"/publish", json={"expected_version": 2}).json()
    assert team["owner_team_id"] == "local-team"
    shared = BOOKS+"/"+team["blueprint_id"]
    assert client.post(shared+"/approve", json=VERSION).json()["version"] == 2
    state = workspace(client)
    error(client.post(shared+"/send-to-workspace", json={
        "workspace_id": state["workspace_id"], "expected_version": 2, "expected_state_version": 9999,
    }), 409, "VERSION_CONFLICT")
    assert client.get(shared).json()["linked_workspace_id"] is None
    propose(client, shared, 2, state)
    assert client.post(shared+"/fork", json={}).json()["status"] == "DRAFT"
