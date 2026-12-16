"""Intake freshness regressions: a successful transport is not a fresh dataset."""
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from rift_oracle.app import create_app
from rift_oracle.ops_runner import (
    IntakeBatch, IntakeRecordInput, OpsRunner, RiotDataDragonIntakeAdapter, SyntheticIntakeAdapter,
)


START = datetime(2026, 12, 13, 12, 0, tzinfo=UTC)


def test_missing_catalog_never_looks_fresh_or_claims_a_patch_check(tmp_path):
    ops = OpsRunner(tmp_path / "ops", mode="CONFIGURED")
    dd = RiotDataDragonIntakeAdapter(cache_path=tmp_path / "missing.sqlite")
    for when in (START, START + timedelta(days=7)):
        assert ops.poll_adapter(dd, now_utc=when)["status"] == "NO_DATA"
        health = ops.build_health_response(now_utc=when)
        assert health.status == "DEGRADED"
        assert health.patch_sync.latest_ddragon_build is None
        assert health.patch_sync.last_checked_at_utc is None
        feed, = health.feeds
        assert feed.status == "NO_DATA"
        assert feed.admitted_count == 0
        assert feed.last_accepted_at_utc is feed.freshness_age_seconds is None
        assert feed.last_success_at_utc == when.isoformat().replace("+00:00", "Z")
    assert not (tmp_path / "missing.sqlite").exists()


def test_no_data_is_visible_in_the_read_only_staff_api(postgres, tmp_path):
    ops = OpsRunner(tmp_path / "ops", mode="CONFIGURED")
    ops.poll_adapter(RiotDataDragonIntakeAdapter(cache_path=tmp_path / "missing.sqlite"))
    with TestClient(create_app(postgres.get_uri(), ops_state_dir=tmp_path / "ops")) as client:
        response = client.get("/v1/ops/health")
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store"
        body = response.json()
        assert body["status"] == "DEGRADED"
        assert body["feeds"][0]["status"] == "NO_DATA"
        assert body["feeds"][0]["last_accepted_at_utc"] is None
        assert body["feeds"][0]["freshness_age_seconds"] is None
        assert str(tmp_path) not in response.text


def test_staleness_survives_empty_duplicate_and_quarantined_polls_until_new_intake(tmp_path):
    store = tmp_path / "ops"
    ops = OpsRunner(store, mode="CONFIGURED", stale_threshold_seconds=60)
    row = IntakeRecordInput("series-one", "v1", {"patch": "16.24"}, "2026-12-10T00:00:00Z")
    partial = IntakeRecordInput("incomplete", "v1", {"partial": True}, "2026-12-10T00:00:00Z", is_partial=True)
    updated = IntakeRecordInput("series-one", "v2", {"patch": "16.25"}, "2026-12-11T00:00:00Z")
    adapter = SyntheticIntakeAdapter(pages={
        None: IntakeBatch([row], "a"),
        "a": IntakeBatch([], "b"),
        "b": IntakeBatch([row], "c"),
        "c": IntakeBatch([partial], "d"),
        "d": IntakeBatch([updated], "e"),
    })
    assert ops.poll_adapter(adapter, now_utc=START)["status"] == "HEALTHY"
    assert ops.build_health_response(now_utc=START + timedelta(seconds=60)).status == "HEALTHY"
    reader = OpsRunner(store, read_only=True)
    for offset in (61, 62, 63):
        now = START + timedelta(seconds=offset)
        poll = ops.poll_adapter(adapter, now_utc=now)
        assert poll["status"] == "STALE" and poll["admitted"] == 0
        emitted = ops.check_stale_state(now_utc=now)
        assert len(emitted) == int(offset == 61)
        health = reader.build_health_response(now_utc=now)
        assert health.status == "DEGRADED"
        feed, = health.feeds
        assert feed.status == "STALE"
        assert feed.last_accepted_at_utc == "2026-12-13T12:00:00Z"
        assert feed.last_success_at_utc == now.isoformat().replace("+00:00", "Z")
        assert feed.freshness_age_seconds == offset
        assert sum(a.code == "STALE_STATE" for a in health.active_alerts) == 1
    assert feed.duplicate_skipped_count == feed.quarantined_count == 1
    after = START + timedelta(seconds=64)
    assert ops.poll_adapter(adapter, now_utc=after)["status"] == "HEALTHY"
    recovered = reader.build_health_response(now_utc=after)
    assert recovered.status == "HEALTHY"
    assert recovered.feeds[0].freshness_age_seconds == 0
    assert all(a.code != "STALE_STATE" for a in recovered.active_alerts)


def test_disappeared_local_catalog_is_unavailable_despite_recent_data(tmp_path):
    ops = OpsRunner(tmp_path / "ops", mode="CONFIGURED")
    fresh = RiotDataDragonIntakeAdapter(versions_fetcher=lambda: b'["16.24.1"]')
    assert ops.poll_adapter(fresh, now_utc=START)["status"] == "HEALTHY"
    missing = RiotDataDragonIntakeAdapter(cache_path=tmp_path / "missing.sqlite")
    when = START + timedelta(seconds=5)
    assert ops.poll_adapter(missing, now_utc=when)["status"] == "NO_DATA"
    health = ops.build_health_response(now_utc=when)
    assert health.status == "DEGRADED"
    feed, = health.feeds
    assert feed.status == "NO_DATA" and feed.admitted_count == 1
    assert feed.freshness_age_seconds == 5
