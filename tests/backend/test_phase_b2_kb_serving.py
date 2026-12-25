"""PA42 HTTP scope, statistical honesty, immutable publication and read budget."""
import hashlib
import json
from pathlib import Path
from random import Random
import secrets
import sqlite3
from statistics import median
from time import perf_counter

from fastapi.testclient import TestClient
import pytest

from rift_oracle.app import create_app
from rift_oracle.kb_store import build_kb
from rift_oracle.kb_service import KbService
from rift_oracle.kb_models import KbQuery
from rift_oracle.ops_runner import OpsRunner
from tests.adapters.test_phase_b2_kb_adapters import Catalog, LEAGUES, edition, rows, source


def fixture(folder, count=5):
    db = folder / "test #1?.sqlite"
    catalog = Catalog([edition(folder, "16.9"), edition(folder, "27.1")])
    records = [r for i in range(count) for r in rows(i, LEAGUES[i % 5])]
    for name in ("CBLOL","LCK CL","ERL","NACL","LDL"):
        records.extend(rows(name, name))
    build_kb(db, catalog, [source(folder, records)], synthetic=True)
    return db


def benchmark_store(folder):
    rng = Random(42)
    db = folder / "budget #1?.sqlite"
    catalog = Catalog([edition(folder, patch, 160) for patch in ("16.9", "16.10", "27.1")])
    records = []
    for i in range(300):
        # Fixed focal pick. Vary allies, opponents and bans over the rest of the roster.
        champions = [1, *rng.sample(range(2, 161), 19)]
        for row in rows(i, LEAGUES[i % 5], ("16.09", "16.10", "27.01")[i % 3]):
            for key, value in row.items():
                if (key.startswith(("pick", "ban")) and key[-1].isdigit() and not key.startswith("pickrole")) or key == "champion":
                    row[key] = "C" + str(champions[int(value.split(" ")[-1].lstrip("C")) - 1])
            row["result"] = str(int(row["result"]) ^ (i % 2))
            records.append(row)
    build_kb(db, catalog, [source(folder, records)], synthetic=True)
    return db


def test_rebuild_and_budget(tmp_path, monkeypatch):
    path = benchmark_store(tmp_path)
    original = path.read_bytes()
    digest = hashlib.sha256(original).hexdigest()
    receipt = Path(str(path)+".sha256.json")
    assert json.loads(receipt.read_text())["sqlite_sha256"] == digest
    assert all(p.stat().st_mode & 0o777 == 0o600 for p in (path, receipt))
    assert benchmark_store(tmp_path).read_bytes() == original
    files = set(tmp_path.iterdir())
    connect = sqlite3.connect

    def verify(database, **kwargs):
        assert database.endswith("?mode=ro&immutable=1") and kwargs == dict(uri=True, timeout=3)
        return connect(database, **kwargs)

    monkeypatch.setattr(sqlite3, "connect", verify)
    service = KbService(path)
    samples = []
    for _ in range(40):
        start = perf_counter()
        assert service.champions(KbQuery(), None).total_matches == 300
        assert service.relations("C1", KbQuery(league="LCK"), None).total_matches == 60
        samples.append((perf_counter() - start) * 1000)
    print("300 matches SHA256", digest, "champions + relations ms p50/p95/max",
          median(samples), sorted(samples)[37], max(samples))
    assert sorted(samples)[37] < 50
    assert files == set(tmp_path.iterdir()) and original == path.read_bytes()


def test_horizon(postgres, tmp_path, monkeypatch):
    db = fixture(tmp_path)
    monkeypatch.setenv("RIFT_KB_DB_PATH", str(db))
    runner = OpsRunner(tmp_path / "ops")
    with TestClient(create_app(postgres.get_uri(), ops_runner=runner)) as client:
        url = "/v1/kb/champions"
        status = client.get("/v1/kb/status").json()
        assert status["available_patches"] == ["26.09","27.01"] and status["total_matches"] == 5
        assert status["structural_champions_count"] == 20
        assert status["quarantine_summary"] == {"ACADEMY_OR_TIER2_EXCLUDED":4,"NON_TIER1_LEAGUE":1}
        assert client.get(url).json()["total_matches"] == 5
        runner.patch_analyzer.register_snapshot(build="27.01.1", observed_at_utc="2027-01-07T00:00:00Z", champions={})
        data = client.get(url).json()
        assert data == client.get(url+"?from_patch=27.1").json() == client.get(url+"?from_patch=27.01").json()
        assert data["total_matches"] == 0 and data["horizon"]["pre_reset_excluded_matches"] == 5
        assert "NEW_REGIME_INSUFFICIENT_PRO_SAMPLE" in data["horizon"]["warnings"]
        hero = data["champions"][0]
        assert hero["games"] == 0 and hero["shrunk_win_rate"] is None and hero["wilson_95"] is None
        assert hero["structural_profile"]["patch_id"] == "27.01"
        assert not client.get(url+"?from_patch=27.2").json()["champions"]
        params = "?from_patch=26.09&league=LCK&role=TOP"
        wide = client.get(url+params).json()
        assert wide["league_counts"] == {"LCK":1} and wide["selected_cohort"] == "LCK"
        assert wide["license_tags"] == ["NON_COMMERCIAL_RESEARCH_ONLY"]
        assert wide["admitted_leagues"] == list(LEAGUES)
        assert wide["horizon"]["pre_reset_matches"] == 1 and wide["horizon"]["active_era_matches"] == 0
        assert "CROSSES_REGIME_RESET_BOUNDARY" in wide["horizon"]["warnings"]
        assert len(wide["champions"]) == 2
        first, second = wide["champions"]
        assert first["wins"] == first["games"] == first["blind_picks"] == 1
        assert first["sparse_support"] and first["shrunk_win_rate"] == 6/11
        assert first["wilson_95"] == pytest.approx([0.20654931437723745,1])
        assert second["lane_delta_15m_avg"] is None and second["lane_delta_15m_n"] == 0
        pairs = client.get(url+"/C1/relations"+params).json()
        assert len(pairs["synergies"]) == 4 and len(pairs["matchups"]) == 5
        assert pairs["horizon"] == wide["horizon"]
        assert [p["lane_delta_15m_avg"] for p in pairs["matchups"] if p["lane_delta_15m_n"]] == [42]
        old = client.get(url+"?from_patch=26.09&to_patch=26.9").json()
        assert not old["horizon"]["crosses_regime_reset_boundary"]
        assert not old["champions"][0]["sparse_support"]
        assert old["champions"][0]["structural_profile"]["patch_id"] == "26.09"
        for query in ("league=CBLOL","league=LCK%20CL","league=ERL","league=LDL","league=NACL",
                      "from_patch=27.2&to_patch=27.01","to_patch=16.9","role=bad","limit=0","from_patch=x"):
            response = client.get(url+"?"+query)
            assert response.status_code == 422 and response.json()["error"]["code"] == "INVALID_SCHEMA"


def test_unavailable(postgres, tmp_path):
    with TestClient(create_app(postgres.get_uri())) as client:
        assert client.get("/v1/kb/status").json()["configured"] is False
        assert client.get("/v1/kb/champions").status_code == 503
    path = tmp_path / "missing"
    with TestClient(create_app(postgres.get_uri(), kb_db_path=path)) as client:
        assert client.get("/v1/kb/status").status_code == 503 and not path.exists()
        path.write_bytes(b"corrupt")
        for route in ("status","champions","champions/C1/relations"):
            response = client.get("/v1/kb/"+route)
            assert response.status_code == 503 and response.json()["error"]["code"] == "SOURCE_UNAVAILABLE"
            assert str(path) not in response.text


@pytest.mark.parametrize("mode", ["LOCAL_LOOPBACK","SHARED_STAFF","ACCOUNTS_OIDC_EMAIL"])
def test_auth(postgres, tmp_path, mode):
    token = secrets.token_urlsafe(24)
    config = {}
    if mode == "SHARED_STAFF":
        config["staff_auth"] = {"accounts":[dict(actor_id="a", team_id="a", display_name="A", role="VIEWER", token=token)]}
    elif mode == "ACCOUNTS_OIDC_EMAIL":
        config["accounts_auth"] = {}
    with TestClient(create_app(postgres.get_uri(), kb_db_path=fixture(tmp_path), **config),
                    base_url="https://testserver") as client:
        def check(status):
            for route in ("status","champions","champions/C1/relations"):
                r = client.get("/v1/kb/"+route)
                assert r.status_code == status and r.headers["cache-control"] == "no-store"
                if status == 200:
                    assert r.json()["cohort_exclusion_policy"] == "TIER1_MAJOR_ONLY"
                    assert r.json()["excluded_scope"] == "NON_TIER1_AND_ACADEMY_EXCLUDED"
                    assert r.json()["evidence_basis"] == "DESCRIPTIVE_PRO_COHORT"
        if config:
            check(401)
            if mode == "SHARED_STAFF":
                client.headers["authorization"] = "Bearer " + token
            else:
                assert client.post("/v1/auth/register", json=dict(email="kb@example.org",password=token)).is_success
        check(200)


def test_active_patch_and_weighted_lane_gold(tmp_path):
    catalog = Catalog([edition(tmp_path, "16.9"), edition(tmp_path, "27.1")])
    records = []
    for i, gold in enumerate(("30", "0", "", "-60")):
        group = list(rows(i, "LCK", "16.9" if i == 0 else "27.1"))
        group[0]["golddiffat15"] = gold
        records.extend(group)
    db = tmp_path / "weighted"
    build_kb(db, catalog, [source(tmp_path, records)], synthetic=True)
    service = KbService(db)
    active = service.champions(KbQuery(), "27.01")
    assert active.total_matches == 3 and active.horizon.pre_reset_excluded_matches == 1
    assert active.horizon.warnings == ["PRE_RESET_ARCHIVAL"]
    assert active.champions[0].lane_delta_15m_avg == -30
    both = service.relations("C1", KbQuery(from_patch="26.09", role="TOP"), "27.01")
    assert both.horizon.active_era_matches == 3 and both.horizon.pre_reset_matches == 1
    lane, = [r for r in both.matchups if r.role == "TOP"]
    assert lane.lane_delta_15m_n == 3 and lane.lane_delta_15m_avg == -10
    assert lane.games == 4 and lane.sparse_support and lane.shrunk_win_rate == 9/14


def test_replacement_and_receipt_mismatch(postgres, tmp_path):
    path = fixture(tmp_path)
    with TestClient(create_app(postgres.get_uri(), kb_db_path=path)) as client:
        assert client.get("/v1/kb/status").json()["total_matches"] == 5
        fixture(tmp_path, 10)
        assert client.get("/v1/kb/status").json()["total_matches"] == 10
        path.write_bytes(path.read_bytes()[:-1] + b"!")
        assert client.get("/v1/kb/status").status_code == 503
