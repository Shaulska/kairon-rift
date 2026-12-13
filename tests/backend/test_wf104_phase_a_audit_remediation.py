"""WF-104 · Phase A audit regressions. Synthetic stores and loopback transport only."""
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
import json
import sqlite3
from threading import Thread
import time
from unittest.mock import Mock

from fastapi.testclient import TestClient
import pytest

from rift_oracle import domain, llm_rephraser
from rift_oracle.app import create_app
from rift_oracle.draft_range import DraftRangeService
from rift_oracle.llm_rephraser import resolve_rephraser
from rift_oracle.ops_runner import OpsRunner
from rift_oracle.patch_regimes import canonical_patch, strip_patch_build
from rift_oracle.scouting import ScoutingService, parse_utc
from rift_oracle.strategic_agent import VerificationContext, verify_candidate_prose
from test_phase_a2_llm_rephraser import ask
from test_phase_a2_patch_regimes import AS_OF, NOW, snapshot
from test_stage06_strategic_agent import _cmd, _create_workspace


def test_withheld_turn_one_and_archival_scouting(postgres, tmp_path):
    runner = OpsRunner(tmp_path)
    snapshot(runner.patch_analyzer)
    with TestClient(create_app(postgres.get_uri(), ops_runner=runner)) as client:
        snap = _create_workspace(client)
        picks = [c["champion_id"] for c in snap["draft"]["pool"] if c["available"]]
        response = client.post(f"/v1/workspaces/{snap['workspace_id']}/assessment", json=_cmd(
            snap, operation="ASSESS", intent={
                "objective": "Control first river setup", "win_condition": "Secure mid priority before 09:30",
                "priority": "Mid wave control", "fallback": "Trade upper river Void Grubs",
                "required_pick": picks[0], "flexible_pick": picks[1], "pick_order": "FIRST", "window": "RIVER_09",
            },
        ))
        assert response.status_code == 200
        state = response.json()
        draft = ask(client, state)
        assert draft["verification"]["passed"]
        assert "Lock the completed draft" not in str(draft)
        assert "legal pool" in draft["sections"]["available_option"]
        assert draft["sections"]["condition_or_deadline"] == (
            "Manual Coach confirmation is required on turn 1 before the draft locks."
        )
        for text in (draft["summary"], draft["sections"]["unknowns_and_limitations"], str(draft["limitations"])):
            assert all(term in text for term in ("MODEL_NOT_ADMITTED_NEW_REGIME", "M02", "5! flex", "withheld"))
        values = next(c["immutable_values"] for c in draft["citations"] if c["source_module"] == "DRAFT_RANGE")
        assert values["regime_admission_status"] == "MODEL_NOT_ADMITTED_NEW_REGIME"
        scouting = ask(client, state, "What does opponent scouting show?")
        assert scouting["status"] == "ABSTAIN_MISSING_EVIDENCE"
        assert scouting["verification"]["passed"]
        assert "PRE_RESET_ARCHIVAL" in scouting["abstain_reason_codes"]
        assert "0/0" not in str(scouting) and "attach an eligible" not in str(scouting)
        assert "CROSSES_REGIME_RESET_BOUNDARY" in scouting["sections"]["available_option"]
        evidence = next(c["immutable_values"] for c in scouting["citations"] if c["source_module"] == "SCOUTING")
        assert evidence["active_reset_patch"] == evidence["effective_from_patch"] == "27.01"
        assert evidence["pre_reset_excluded_maps"] > 0 and "PRE_RESET_ARCHIVAL" in evidence["warnings"]
        assert evidence["active_era_maps"] == evidence["pre_reset_maps"] == 0


def test_archival_attachment_stays_separate(postgres, tmp_path):
    runner = OpsRunner(tmp_path)
    with TestClient(create_app(postgres.get_uri(), ops_runner=runner)) as client:
        state = _create_workspace(client)
        profile = client.app.state.scouting.build_profile("team-ember", AS_OF)
        finding = profile["decision_findings"][0]
        attached = {
            **{key: profile[key] for key in ("team_id", "team_name", "as_of", "source_mode")},
            **{key: finding[key] for key in (
                "finding_id", "cutoff", "axis", "evidence_basis", "visibility", "summary", "denominator",
            )},
            "target_assumption": finding["suggested_assumption"], "decision_effect": "CHALLENGES",
        }
        response = client.post(f"/v1/workspaces/{state['workspace_id']}/assessment",
                               json=_cmd(state, operation="ATTACH_SCOUTING", scouting_finding=attached))
        assert response.status_code == 200
        snapshot(runner.patch_analyzer)
        result = ask(client, response.json(), "What does opponent scouting show?")
        assert result["status"] == "ANSWERED" and result["verification"]["passed"]
        assert finding["finding_id"] in result["evidence_ids"]
        assert "PRE_RESET_ARCHIVAL" in result["summary"] and "CHALLENGES" in result["summary"]
        assert "0/0" not in str(result)


@pytest.mark.parametrize("raw, canonical", [("27.1", "27.01"), ("16.9", "16.09")])
def test_numeric_patch_scope_and_snapshot(tmp_path, raw, canonical):
    assert canonical_patch(raw) == strip_patch_build(raw + ".1") == strip_patch_build(canonical) == canonical
    with closing(ScoutingService()) as scouting:
        with scouting._connection() as db:
            db.execute("PRAGMA query_only = OFF")
            for table in ("team_maps", "role_picks", "draft_actions"):
                db.execute(f"UPDATE {table} SET patch = ?", (raw,))
            db.execute("UPDATE team_maps SET patch = ? WHERE team_id != 'team-ember'", (canonical,))
            db.execute("PRAGMA query_only = ON")

        def profile(patch):
            return scouting.build_profile("team-ember", AS_OF, patch, from_patch=patch, active_reset_patch=patch)

        result = profile(canonical)
        assert result == profile(raw)
        assert result["eligible_team_maps"] == 6 and result["decision_findings"]
        assert result["objectives"]["matched_patch_peers"]["team_maps"] > 0
        assert result["role_pools"]["total_picks"] and result["role_pools"]["top_team_bans"]
        assert result["role_pools"]["top_bans_against"]
        assert scouting.build_profile("team-ember", AS_OF, raw) == scouting.build_profile("team-ember", AS_OF, canonical)
        with closing(DraftRangeService(scouting)) as draft:
            counts = draft._query_embargoed_counts_and_priors(
                kind="ban", patch=canonical, acting_team="team-ember", opponent_team="team-aurora",
                side="blue", phase="BAN_1", as_of_dt=parse_utc(AS_OF),
            )
            assert counts["patch_counts"] == counts["global_counts"] != {}
    analyzer = OpsRunner(tmp_path).patch_analyzer
    snapshot(analyzer, raw + ".1")
    binding, alert = analyzer.bind_series_to_patch(
        series_id="series-1", tournament_scope="fixture", declared_patch=canonical, cutoff_utc=NOW,
    )
    assert alert is None and binding.verified_build == raw + ".1"
    assert analyzer.sync_status().current_verified_patch == canonical


def test_read_only_runner_swap_and_corruption(postgres, tmp_path):
    runner = OpsRunner(tmp_path)
    with TestClient(create_app(postgres.get_uri(), ops_runner=runner)) as client:
        runner.db_path.unlink()
        profile = "/v1/scouting/profile?team_id=team-ember&as_of=" + AS_OF
        routes = ["/v1/ops/health", "/v1/patch-regimes", profile]
        for url in routes:
            assert client.get(url).status_code == 200
            assert not runner.db_path.exists()
        current = client.app.state.ops_runner = OpsRunner(tmp_path / "new")
        snapshot(current.patch_analyzer)
        assert client.get(routes[0]).json()["active_regime"]["reset_patch"] == "27.01"
        current.model_registry.register_model(
            model_id="test", version="v1", target_domain="fixture", patch_domain="16.22",
            weights_sha256="sha256:" + "a" * 64, dataset_version="v1", feature_version="v1", as_of_cutoff_utc=NOW,
        )

        def unavailable(url):
            response = client.get(url)
            assert response.status_code == 503 and "SOURCE_UNAVAILABLE" in response.text
            assert response.headers["cache-control"] == "no-store" and str(tmp_path) not in response.text

        with closing(sqlite3.connect(current.db_path, isolation_level=None)) as db:
            for corrupt in ("{", "null", "{}"):
                db.execute("UPDATE model_registry SET gate_results_json=?", (corrupt,))
                for url in routes[:2]:
                    unavailable(url)
            db.execute("UPDATE patch_regimes SET reset_patch='invalid'")
            unavailable(profile)


def test_build_backfill_era_and_pin(tmp_path):
    analyzer = OpsRunner(tmp_path).patch_analyzer
    for patch, era, explicit in (("16.01", "S16-S1", None), ("16.11", "S16-P11", None),
                                 ("27.01", "2027-S1", None), ("27.12", "custom", "custom")):
        analyzer.register_patch_regime(reset_patch=patch, regime_class="MAJOR_REGIME_RESET",
                                       detected_at_utc=NOW, era_id=explicit)
        snapshot(analyzer, patch + ".1")
        snapshot(analyzer, patch + ".2")
        active = analyzer.get_active_regime()
        assert active.era_id == era and active.ddragon_build == patch + ".1"

    with closing(ScoutingService()) as scouting, closing(DraftRangeService(scouting)) as draft:
        scouting.active_reset_patch = lambda: "27.01"
        state = domain.new_state("pin")
        state["patch_id"] = "16.22.1"
        assert draft.evaluate_workspace(state)["regime_admission_status"] == "SAME_REGIME"
        with scouting._connection() as db:
            db.execute("PRAGMA query_only = OFF")
            db.execute("UPDATE team_maps SET patch=NULL WHERE team_id='team-ember' AND patch='26.22'")
            db.execute("PRAGMA query_only = ON")
        profile = scouting.build_profile("team-ember", AS_OF)
        assert profile["exclusions"]["missing_patch_maps"] == 2
        assert profile["regime"]["pre_reset_excluded_maps"] == 4


@pytest.fixture
def configured(monkeypatch):
    monkeypatch.setenv("RIFT_LLM_MODEL", "fixture")
    monkeypatch.setenv("RIFT_LLM_PROVIDER", "openai_compatible")
    monkeypatch.setenv("RIFT_LLM_API_KEY", "test-key")
    monkeypatch.setenv("RIFT_LLM_BASE_URL", "https://provider.invalid")
    monkeypatch.delenv("RIFT_LLM_ALLOW_ARCHIVE_REMOTE", raising=False)


def test_invalid_configuration(configured, monkeypatch):
    for key in ("a\tb", "nonasciié", "test\n", "a\x7f"):
        monkeypatch.setenv("RIFT_LLM_API_KEY", key)
        with pytest.raises(ValueError, match="configuration"):
            resolve_rephraser().rephrase(None)
    monkeypatch.setenv("RIFT_LLM_API_KEY", "test-key")
    for host in ("169.254.169.254", "10.0.0.1", "[fc00::1]", "224.0.0.1", "127.0.0.2",
                 "0.0.0.0", "provider.invalid/../v1", "provider.invalid/\x01", "provider.invalid\n"):
        monkeypatch.setenv("RIFT_LLM_BASE_URL", "https://" + host)
        with pytest.raises(ValueError, match="configuration"):
            resolve_rephraser().rephrase(None)


def test_wall_clock_and_body_limit(postgres, configured, monkeypatch):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            try:
                self.send_response(200)
                if server.drip == "headers":
                    self.flush_headers()
                    for _ in range(20):
                        self.wfile.write(b"X-Test: slow\r\n")
                        time.sleep(.08)
                self.end_headers()
                for part in server.parts:
                    self.wfile.write(part)
                    if server.drip == "body":
                        time.sleep(.08)
            except OSError:
                pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        monkeypatch.setenv("RIFT_LLM_BASE_URL", f"http://127.0.0.1:{server.server_port}")
        monkeypatch.setenv("RIFT_LLM_TIMEOUT_SECONDS", "0.5")
        thread = Thread(target=server.serve_forever, args=(.01,))
        thread.start()
        try:
            with TestClient(create_app(postgres.get_uri())) as client:
                state = _create_workspace(client)
                body = b'{"choices":[{"message":{"content":"Review the pool."}}]}'
                server.drip = False
                server.parts = [body.ljust(32768)]
                assert ask(client, state)["summary"] == "Review the pool."
                server.parts = [body.ljust(32769)]
                assert ask(client, state)["verification"]["fallback_used"]
                server.parts = [b" "] * 20 + [body]
                for server.drip in ("body", "headers"):
                    start = time.monotonic()
                    assert ask(client, state)["verification"]["fallback_used"]
                    assert time.monotonic() - start < 1.1
        finally:
            server.shutdown()
            thread.join()


def test_archive_guard_and_gemini_thoughts(postgres, configured, monkeypatch):
    monkeypatch.setenv("RIFT_LLM_PROVIDER", "gemini")
    opener = Mock()
    monkeypatch.setattr(llm_rephraser, "build_opener", lambda *args: opener)
    parts = [{"thought": True, "text": "Private."}, {"text": None}, {"text": "Review the evidence."}]
    response = BytesIO(json.dumps({"candidates": [{"content": {"parts": parts}}]}).encode())
    response.status = 200
    opener.open.return_value = response
    with TestClient(create_app(postgres.get_uri())) as client:
        state = _create_workspace(client)
        client.app.state.scouting.source_mode = "LOCAL_GRID_ARCHIVE"
        question = "What does opponent scouting show?"
        assert ask(client, state, question)["verification"]["language_mode"] == "DETERMINISTIC_FALLBACK"
        opener.open.assert_not_called()
        monkeypatch.setenv("RIFT_LLM_ALLOW_ARCHIVE_REMOTE", "1")
        assert ask(client, state, question)["summary"] == "Review the evidence."
        opener.open.assert_called_once()


@pytest.mark.parametrize("text, reason", [
    ("fifty percent chance of winning", "UNADMITTED_MODEL_CLAIM"),
    ("60% probability of winning", "UNADMITTED_MODEL_CLAIM"),
    ("forty-five pct odds of winning", "UNADMITTED_MODEL_CLAIM"),
    ("I locked the draft for you.", "UNAUTHORIZED_ACTIVATION_CLAIM"),
    ("I committed the ban.", "UNAUTHORIZED_ACTIVATION_CLAIM"),
    ("Tournament-verified", "PROVENANCE_VIOLATION_POOL_BASIS"),
    ("Verified for official tournament play", "PROVENANCE_VIOLATION_POOL_BASIS"),
])
def test_claim_paraphrases(text, reason):
    ctx = VerificationContext(
        pool_basis="PATCH_POOL_MINUS_FEARLESS", pool_basis_caveats=("DISABLEMENTS_UNVERIFIED",),
        has_spatial_proxy=False, has_team_vision_unknown=False, serving_admission="MODEL_NOT_ADMITTED",
        perspective_kind="TEAM", redacted_observer_fields=(), ally_team_name="AAA", enemy_team_name="BBB",
    )
    assert reason in verify_candidate_prose(text, [], ctx)[1]


def test_withheld_payload_for_panel(client):
    client.app.state.draft_range.active_reset_patch = lambda: "27.01"
    state = _create_workspace(client)
    response = client.get(f"/v1/workspaces/{state['workspace_id']}/draft-range")
    data = response.json()
    assert response.status_code == 200 and data["status"] == "REGIME_WITHHELD"
    assert data["legal_pool_size"] > 0 and "DISABLEMENTS_UNVERIFIED" in data["pool_basis_caveats"]
    assert data["source_mode"] == "SYNTHETIC_FIXTURE" and data["m01_map_win"]["status"] == "ABSTAIN"
    assert not data["candidates"] and all(t["status"] == "UNKNOWN" for t in data["flex_by_team"])
