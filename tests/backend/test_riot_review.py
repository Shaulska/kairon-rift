"""Hosted review boundaries. No third-party requests or live player records."""
from rift_oracle.hosted import create_hosted_app
from rift_oracle.hosted_ops import migrate
from tests.backend.test_pr4_intel_and_adapters import _build_matchups_kb_with_soloq
from tests.backend.test_pr5_hosted_service import _client, _isolated_hosted_db, _provision_and_onboard_teams


def test_temporary_public_proof_is_exact_optional_and_not_an_api_key(postgres, tmp_path, monkeypatch):
    static = tmp_path / "public"
    static.mkdir()
    (static / "index.html").write_text("Sign in")
    (static / "riot.txt").write_text("old proof")
    key = "KAIRON_RIOT_SITE_VERIFICATION"
    with _isolated_hosted_db(postgres.get_uri(), tmp_path) as cfg:
        app = create_hosted_app(cfg, serve_static_dir=static)
        with _client(app) as browser:
            for invalid in ("", "RGAPI-fake", "x-rgapi-fake", "two\\nlines", "<html>", "a" * 257):
                monkeypatch.setenv(key, invalid)
                denied = browser.get("/riot.txt")
                assert denied.status_code == 404 and not denied.content
            proof = "public-site_check.123="
            monkeypatch.setenv(key, proof)
            response = browser.get("/riot.txt")
            assert response.status_code == 200 and response.text == proof
            assert response.headers["content-type"].startswith("text/plain")
            assert response.headers["cache-control"] == "no-store"
            assert not response.cookies and browser.head("/riot.txt").status_code == 200
            monkeypatch.delenv(key)
            assert browser.get("/riot.txt").status_code == 404


def test_hosted_practice_stays_off_even_when_kb_contains_records(postgres, tmp_path):
    db = _build_matchups_kb_with_soloq(tmp_path)
    with _isolated_hosted_db(postgres.get_uri(), tmp_path) as cfg:
        migrate(cfg)
        app = create_hosted_app(cfg, kb_db_path=db)
        with _client(app) as anonymous:
            assert anonymous.get("/v1/soloq/signals").status_code == 401
        clients = _provision_and_onboard_teams(cfg, app)
        try:
            for coach in (clients["coach_a"], clients["coach_b"]):
                for suffix in ("", "?include_unverified_aliases=true", "?team_id=Aurora&limit=100"):
                    result = coach.get("/v1/soloq/signals" + suffix)
                    assert result.status_code == 200
                    body = result.json()
                    assert not body["configured"] and not body["include_unverified_aliases"]
                    assert body["tracked_verified_accounts"] == body["tracked_unverified_accounts"] == 0
                    assert body["total_soloq_games"] == 0 and body["sqlite_sha256"] is None
                    assert body["champions"] == body["pocket_pick_alerts"] == []
                for query in ("mode=1v1&lane=TOP&champion_id=C1", "mode=2v2&lane=BOT_2V2&champion_id=C4"):
                    stage = coach.get("/v1/kb/matchups?" + query).json()
                    assert stage["total_matches"] > 0 and stage["matchups"]
                    assert all(row["soloq_reference"] == [] for row in stage["matchups"])
        finally:
            for client in clients.values():
                client.close()
