"""Offline registry tests use artificial Data Dragon lists and private temporary stores."""
from contextlib import closing
import json
import sqlite3

from fastapi.testclient import TestClient
import pytest

from rift_oracle import patch_registry
from rift_oracle.adapters.riot_static import CatalogError
from rift_oracle.app import create_app
from rift_oracle.draft_range import MODEL_PATCH_DOMAIN
from rift_oracle.ops_runner import OpsRunner
from rift_oracle.patch_regimes import evaluate_model_regime_status

NOW = "2026-12-26T09:00:00Z"


def test_index_order_build_versions_and_season_boundary():
    feed = json.dumps(["17.1.1", "16.2.1", "16.1.10", "16.1.2", "15.1.1", "14.1.1", "lolpatch_7.3"]).encode()
    assert patch_registry.published_builds(feed, 2026) == ["15.1.1", "16.1.10", "16.2.1"]
    assert patch_registry.published_builds(feed, 2027)[-1] == "17.1.1"
    assert MODEL_PATCH_DOMAIN == "25.01-26.17"
    assert evaluate_model_regime_status(MODEL_PATCH_DOMAIN, "26.01", None) == "SAME_REGIME"
    assert evaluate_model_regime_status(MODEL_PATCH_DOMAIN, "27.01", None) == "MODEL_NOT_ADMITTED_NEW_REGIME"


@pytest.mark.parametrize("raw", [b"{}", b"[]", b'["16.1.1","16.3.1"]', b'["16.2.1"]',
                                 b'["16.0.1"]', b'["lolpatch_7.3"]', b'["16.1.1",null]'])
def test_reject_partial_or_invalid_index(raw):
    with pytest.raises(CatalogError):
        patch_registry.published_builds(raw, 2026)


def test_sync_repeat_failures_and_existing_overrides(tmp_path, monkeypatch):
    path = tmp_path / "registry"
    feed = b'["16.2.1","16.1.1","15.1.1"]'

    def fetch(url, limit):
        assert url == "/api/versions.json" and limit == 2 * 1024 * 1024
        return feed

    monkeypatch.setattr(patch_registry, "official_get", fetch)
    writer = OpsRunner(path, mode="CONFIGURED").patch_analyzer
    writer.register_patch_regime(reset_patch="26.02", detected_at_utc=NOW, regime_class="MID_SEASON_SHIFT")
    receipt = patch_registry.sync_registry(path)
    assert receipt["latest_patch"] == "26.02" and receipt["default_from_patch"] == "26.01"
    reader = OpsRunner(path, read_only=True)
    before = reader.patch_analyzer.list_regimes()
    assert [r.status for r in before] == ["RECORDED", "ACTIVE", "ARCHIVED"]
    assert before[0].regime_class == "MID_SEASON_SHIFT" and before[0].detected_at_utc == NOW
    assert before[1].ddragon_build == "16.1.1" and before[1].era_id == "2026-S1"
    patch_registry.sync_registry(path)
    assert reader.patch_analyzer.list_regimes() == before
    feed = b'["16.3.1"]'
    with pytest.raises(CatalogError):
        patch_registry.sync_registry(path)
    with pytest.raises(PermissionError):
        reader.patch_analyzer.register_dragon_history(["16.3.1"], observed_at_utc=NOW)
    with pytest.raises(ValueError):
        writer.register_patch_regime(reset_patch="26.03", ddragon_build="16.4.1",
                                     detected_at_utc=NOW, regime_class="MINOR_BALANCE")
    with closing(sqlite3.connect(reader.db_path)) as db:
        db.execute("""CREATE TRIGGER fail_before_publish BEFORE INSERT ON patch_regimes
                    WHEN NEW.reset_patch = '26.04' BEGIN SELECT RAISE(ABORT, 'fail'); END""")
    with pytest.raises(sqlite3.IntegrityError):
        writer.register_dragon_history(["16.3.1", "16.4.1"], observed_at_utc=NOW)
    assert reader.patch_analyzer.list_regimes() == before
    assert reader.db_path.stat().st_mode & 0o777 == 0o600


def test_app_observes_full_registry_change_without_restart(tmp_path, postgres):
    path = tmp_path / "registry"
    writer = OpsRunner(path, mode="CONFIGURED").patch_analyzer
    writer.register_dragon_history(["15.1.1", "16.1.1", "16.24.1"], observed_at_utc=NOW)
    with TestClient(create_app(postgres.get_uri(), ops_state_dir=path)) as client:
        first = client.get("/v1/patch-regimes").json()
        assert first["configured"] and first["default_from_patch"] == "26.01"
        assert first["regimes"][0]["ddragon_build"] == "16.24.1"
        assert first["model_regime_status"]["M02_L2_cond"] == "SAME_REGIME"
        writer.register_dragon_history(["17.1.1"], observed_at_utc="2027-01-07T00:00:00Z")
        second = client.get("/v1/patch-regimes").json()
        assert second["default_from_patch"] == "27.01"
        assert second["model_regime_status"]["M02_L2_cond"] == "MODEL_NOT_ADMITTED_NEW_REGIME"
        assert sum(r["applies_as_default_floor"] for r in second["regimes"]) == 1
