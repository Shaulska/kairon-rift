# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""Fictional stage games for role navigation, smoothing and public isolation."""
import json

import pytest
from fastapi.testclient import TestClient

from rift_oracle.app import create_app
from rift_oracle.draft_forge_models import DraftForgeEvaluateRequest
from rift_oracle.hosted import create_hosted_app
from rift_oracle.hosted_store import migrate
from rift_oracle.kb_store import build_kb
from tests.adapters.test_phase_b2_kb_adapters import Catalog, edition, rows, source

FORGE = "/v1/draft-forge/evaluate"

# One frequent losing lineup and four winning alternatives per role.
LINEUPS = [
    "Ornn Vi Ahri Jinx Rakan",
    "Gnar Sejuani Orianna Ashe Nautilus",
    "Rumble Poppy Syndra Jhin Lulu",
    "KSante XinZhao Azir Caitlyn Leona",
    "Renekton Nocturne Akali Ezreal Alistar",
]


def navigation_kb(folder, catalog_ids=()):
    lineups = [line.split() for line in LINEUPS]
    bans = "Viego Zed Shaco Sona Jax Seraphine Yasuo Yone Garen Yuumi".split()
    ids = list(dict.fromkeys([cid for line in lineups for cid in line] + bans + list(catalog_ids)))
    path = edition(folder, "27.1", len(ids))
    data = json.loads(path.read_text())
    data["data"] = {cid: dict(row, id=cid, name=cid) for cid, row in zip(ids, data["data"].values())}
    path.write_text(json.dumps(data))
    records = []
    for game, index in enumerate([1, 1, 1, 2, 2, 3, 4]):
        picks = lineups[index] + lineups[0] + bans[game:] + bans[:game]
        for row in rows(game, "LCK", "27.01"):
            row["champion"] = picks[int(row["champion"].split()[-1]) - 1]
            for key, value in row.items():
                if key.startswith(("pick", "ban")) and value.startswith("C"):
                    row[key] = picks[int(value[1:]) - 1]
            records.append(row)
    kb = folder / "navigation.sqlite"
    build_kb(kb, Catalog([path]), [source(folder, records)], synthetic=True)
    return kb


def test_role_sort(postgres, tmp_path):
    ids = [f"Extra{i}" for i in range(138)]
    with TestClient(create_app(postgres.get_uri(), kb_db_path=navigation_kb(tmp_path, ids))) as client:
        query = DraftForgeEvaluateRequest(next_role="TOP", sort_by="WIN_RATE", limit=200)
        result = client.post(FORGE, json=query.model_dump(mode="json")).json()
        ranked = result["candidates"]
        assert len(ranked) == 173
        assert [c["champion_id"] for c in ranked[:5]] == ["Gnar", "Rumble", "KSante", "Renekton", "Ornn"]
        assert [c["shrunk_win_rate"] for c in ranked[:5]] == pytest.approx([8/13, 7/12, 6/11, 6/11, 5/17])
        assert all(c["games"] == 0 and c["shrunk_win_rate"] is None for c in ranked[5:])
        assert ranked[5]["bans"] == 7 and not ranked[-1]["bans"]
        presence = client.post(FORGE, json={"next_role": "TOP", "sort_by": "PRESENCE", "limit": 200}).json()["candidates"]
        assert [c["champion_id"] for c in presence[:5]] == ["Ornn", "Gnar", "Rumble", "KSante", "Renekton"]
        assert all(c["games"] > 0 for c in presence[:5])
        assert presence[5]["games"] == 0 and presence[5]["bans"] == 7
        assert client.post(FORGE, json={"limit": 201}).status_code == 422


def test_public_sort_and_role_reference(postgres, tmp_path, monkeypatch):
    from tests.backend.test_pr5_hosted_service import _client, _isolated_hosted_db
    from tests.backend.test_wf159_public_free_tier_clash import denied

    monkeypatch.setenv("RIFT_PUBLIC_FREE_TIER", "1")
    with _isolated_hosted_db(postgres.get_uri(), tmp_path) as cfg:
        migrate(cfg)
        with _client(create_hosted_app(cfg, kb_db_path=navigation_kb(tmp_path))) as client:
            query = {"next_role": "TOP", "sort_by": "WIN_RATE"}
            for context in ({"pool_workspace_id": "other"}, {"opponent_frame": {"mode": "WORKSPACE_SCOUTING"}}):
                denied(client.post(FORGE, json=query | context))
            result = client.post(FORGE, json=query).json()
            assert result["m04_composition_model"]["estimate"] is None
            assert result["m04_composition_model"]["admission_status"] == "MODEL_NOT_ADMITTED"
            assert result["candidates"][0]["champion_id"] == "Gnar"
            assert all(c["coach_override"] is None for c in result["candidates"])
            reference = client.get("/v1/kb/champions?league=ALL_TIER1&role=TOP&limit=12").json()
            assert reference["role"] == "TOP" and reference["total_matches"] == 7
            top = reference["champions"]
            assert [c["champion_id"] for c in top] == ["Ornn", "Gnar", "Rumble", "KSante", "Renekton"]
            assert [c["games"] for c in top] == [7, 3, 2, 1, 1]
            assert top[1]["shrunk_win_rate"] == pytest.approx(8/13)
            assert top[1]["presence_rate"] == pytest.approx(3/7)
