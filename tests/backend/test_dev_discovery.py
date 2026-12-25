"""Opt-in local data discovery never changes clean-clone defaults."""
from __future__ import annotations

import sqlite3

from scripts.dev import discover_local_data


def _scouting_store(path, source_mode, *, with_receipts):
    with sqlite3.connect(path) as conn:
        conn.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        conn.executemany("INSERT INTO meta VALUES (?, ?)", [("source_mode", source_mode), ("source_commit", "fixture")])
        for table in ("team_maps", "role_picks", "draft_actions"):
            receipt_column = ", source_received_at TEXT" if with_receipts else ""
            conn.execute(f"CREATE TABLE {table} (released_at TEXT NOT NULL{receipt_column})")


def test_local_data_discovery_prefers_grid_archive_and_finds_external_stores(tmp_path):
    data_dir = tmp_path / "kairon-local-data"
    starter = tmp_path / "stl-hackathon-2026-grid-starter"
    data_dir.mkdir()
    (data_dir / "tier1_kb.sqlite").touch()
    (data_dir / "riot").mkdir()
    (data_dir / "riot" / "catalog.sqlite3").touch()
    (data_dir / "scouting_stage02.sqlite").touch()
    (data_dir / "ops").mkdir()

    stage = starter / "kairon-stage01-v016"
    stage.mkdir(parents=True)
    grid_scouting = stage / "scouting_stage02.sqlite"
    _scouting_store(grid_scouting, "LOCAL_GRID_ARCHIVE", with_receipts=False)
    frozen = stage / "kr-grid-02-frozen"
    frozen.mkdir()
    (frozen / "frozen_manifest.json").write_text("{}", encoding="utf-8")

    discovered = discover_local_data(data_dir, starter)

    assert discovered["kb_db"] == (data_dir / "tier1_kb.sqlite").resolve()
    assert discovered["catalog_path"] == (data_dir / "riot" / "catalog.sqlite3").resolve()
    assert discovered["scouting_db"] == grid_scouting.resolve()
    assert discovered["m02_frozen_dir"] == frozen.resolve()
    assert discovered["source_root"] == starter.resolve()
    assert discovered["ops_state_dir"] == (data_dir / "ops").resolve()


def test_local_data_discovery_is_read_only_when_no_sources_exist(tmp_path):
    data_dir = tmp_path / "missing-data"
    starter = tmp_path / "missing-starter"

    assert discover_local_data(data_dir, starter) == {}
    assert not data_dir.exists()


def test_stale_leaguepedia_store_is_skipped_until_receipt_schema_is_rebuilt(tmp_path):
    data_dir = tmp_path / "kairon-local-data"
    data_dir.mkdir()
    stale_store = data_dir / "scouting_stage02.sqlite"
    _scouting_store(stale_store, "LEAGUEPEDIA_ARCHIVE", with_receipts=False)

    discovered = discover_local_data(data_dir, tmp_path / "missing-starter")

    assert "scouting_db" not in discovered
    assert discovered["rebuild_scouting_db"] == stale_store.resolve()