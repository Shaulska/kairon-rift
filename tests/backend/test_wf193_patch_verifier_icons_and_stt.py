"""WF-193 regression controls for evidence, local catalog assets and dictation."""

import json
import sqlite3
import struct
from types import SimpleNamespace
import zlib

import psycopg
import pytest

from rift_oracle import copilot_service
from rift_oracle.adapters.riot_catalog import DEFAULT_CACHE, CatalogError, read_ability_icon, read_champion_kit, refresh_catalog
from rift_oracle.copilot_service import _verified
from rift_oracle.hosted import create_hosted_app
from rift_oracle.kb_service import KbService
from tests.backend.test_wf163_navigation_and_sorting import navigation_kb
from tests.backend.test_pr5_hosted_service import _client
from tests.backend.test_wf170_hosted_security import hosted
from tests.backend.test_wf171_champion_kits_and_tactical_ruleset import FullFiles
from tests.backend.test_wf172_copilot_llm_and_voice import AUDIO, HEADER, local, no_external_provider
from tests.backend.test_wf173_copilot_actions_and_brief import ask
from tests.backend.test_wf185_p0_matchups_2v2_and_rich_kits import real_catalog
from tests.backend.test_wf189_coaching_accuracy_and_copilot import L03, L04, L05


@pytest.fixture
def patch_facts():
    return dict(
        catalog=dict(Nocturne="Nocturne", Rumble="Rumble", Ziggs="Ziggs", Poppy="Poppy"),
        cached_diff={
            "status": "ready", "from": "16.23.1", "to": "16.24.1", "unchanged_champions": ["Rumble"],
            "changes": [
                dict(champion_id="Nocturne", name="Nocturne", changes=[
                    dict(field="armor_per_level", before=4.2, after=4.6),
                    dict(field="spellblock_per_level", before=1.55, after=2.05)]),
                dict(champion_id="Ziggs", name="Ziggs", changes=[
                    dict(field="mp", before=480, after=420),
                    dict(field="mp_per_level", before=23.5, after=40)]),
                dict(champion_id="Poppy", name="Poppy", changes=[
                    dict(field="Q.cooldown_burn", before="8/7/6", after="9/7/5")]),
            ],
        })


@pytest.mark.parametrize("claim", [
    "Nocturne gained attack speed this patch.",
    "Nocturne lost armor this patch.",
    "Nocturne was nerfed.",
    "Both Rumble and Nocturne benefit from the current patch's durability tuning.",
    "Nocturne gained armor growth 4.6 to 4.2.",
    "Rumble gained armor growth 4.2 to 4.6.",
    "Nocturne gained damage.",
    "Nocturne received extra attack speed this patch.",
    "Nocturne attack speed went up.",
    "This patch gives Nocturne more health.",
    "Nocturne gained health and armor growth.",
    "Nocturne gained armor growth and attack speed.",
    "Nocturne gained armor growth and lost MR growth.",
    "Nocturne's Q cooldown was lowered.",
    "Nocturne's armor growth was reduced.",
    "Nocturne is stronger this patch.",
    "Nocturne was unchanged, whereas Rumble gained armor growth.",
    "Rumble was unchanged, but Nocturne has no changes.",
    "Rumble and Nocturne gained armor growth.",
    "Nocturne gained armor growth 1.55 to 2.05.",
    "Nocturne gained base armor this patch.",
    "Ziggs was buffed.", "Ziggs lost mana growth.", "Ziggs gained mana.",
    "Poppy Q cooldown increased.", "Poppy Q cooldown decreased from 8/7/6 to 9/7/5.",
    "Rumble has no cached 16.24.1 to 16.23.1 stat changes.",
])
def test_block_patch_claim(patch_facts, claim):
    assert not _verified(claim, patch_facts)


@pytest.mark.parametrize("claim", [
    "Nocturne gained armor growth 4.2 to 4.6 and MR growth 1.55 to 2.05. "
    "Rumble has no cached 16.23.1 to 16.24.1 stat changes.",
    "Rumble was unchanged, while Nocturne gained armor growth 4.2 to 4.6.",
    "Rumble was unchanged and Nocturne was changed.",
    "Rumble was unchanged; Nocturne gained armor growth.",
    "Rumble \u0431\u0435\u0437 \u0438\u0437\u043c\u0435\u043d\u0435\u043d\u0438\u0439, \u0430 "
    "Nocturne \u043f\u0440\u0438\u0440\u043e\u0441\u0442 \u0431\u0440\u043e\u043d\u0438 \u0432\u044b\u0440\u043e\u0441.",
    "Nocturne's MR growth increased, whereas Rumble was unchanged.",
    "Ziggs lost mana 480 to 420 and gained mana growth 23.5 to 40.",
    "Poppy Q cooldown changed from 8/7/6 to 9/7/5.",
])
def test_verify_patch_claim(patch_facts, claim):
    assert _verified(claim, patch_facts)


def icon(pixel=b"\x22"):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 64, 64, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress((b"\0" + pixel * 192) * 64)) + chunk(b"IEND", b""))


class IconFiles(FullFiles):
    def __init__(self):
        super().__init__()
        self.edit = self.images
        self.filename = "Wukong_P.png"
        self.passive = icon()

    def images(self, doc):
        for cid in self.rows:
            kit = doc["data"][cid]
            kit["passive"]["image"] = {"full": self.filename if cid == "MonkeyKing" else "Glass_P.png"}
            for slot, spell in zip("QWER", kit["spells"]):
                spell["image"] = {"full": cid + slot + "_Wrapper.png"}

    def __call__(self, path, limit):
        if "/img/passive/" in path:
            return self.passive
        if "/img/spell/" in path:
            return icon()
        return super().__call__(path, limit)


def test_icon_publication_and_legacy(tmp_path):
    cache = tmp_path / "catalog.sqlite3"
    files = IconFiles()
    refresh_catalog(cache, fetch=files, include_icons=False)
    with sqlite3.connect(cache) as db:
        pins = db.execute("SELECT * FROM champion_kits").fetchall()
        db.executescript("DROP TABLE ability_refs; DROP TABLE ability_icons;")
    legacy = read_champion_kit(cache, "MonkeyKing").kit
    assert all(slot.image_url is None for slot in [legacy.passive, *legacy.spells])
    assert read_ability_icon(cache, "90.10.1", files.filename) is None
    refresh_catalog(cache, fetch=files, include_icons=True)
    kit = read_champion_kit(cache, "MonkeyKing").kit
    assert kit.passive.image_url == "/v1/catalog/images/spells/90.10.1/Wukong_P.png"
    assert kit.spells[0].image_url.endswith("/MonkeyKingQ_Wrapper.png")
    with sqlite3.connect(cache) as db:
        assert db.execute("SELECT * FROM champion_kits").fetchall() == pins
        assert db.execute("SELECT count(*) FROM ability_refs").fetchone() == (10,)
    for invalid in ("wukong_P.png", "../Wukong_P.png", "_P.png", "Absent.png", "Glass.png"):
        assert read_ability_icon(cache, "90.10.1", invalid) is None
    files.passive = icon()[:-1]
    with pytest.raises(CatalogError, match="PNG"):
        refresh_catalog(cache, fetch=files, patch="90.9")
    files.passive = icon(b"\x11")
    with pytest.raises(CatalogError, match="COLLISION"):
        refresh_catalog(cache, fetch=files)
    files.filename = "MonkeyKingQ_Wrapper.png"
    with pytest.raises(CatalogError, match="COLLISION"):
        refresh_catalog(cache, fetch=files, patch="90.9")
    files.filename = "../bad.png"
    with pytest.raises(CatalogError, match="FILENAME"):
        refresh_catalog(cache, fetch=files)
    assert read_ability_icon(cache, "90.10.1", "Wukong_P.png") == icon()
    assert read_ability_icon(cache, "90.9.10", "Glass_P.png") is None
    with sqlite3.connect(cache) as db:
        assert db.execute("SELECT count(*) FROM editions").fetchone() == (1,)
        db.execute("UPDATE ability_icons SET png=?", (icon(b"\x11"),))
    assert read_ability_icon(cache, "90.10.1", "Wukong_P.png") is None


def test_hosted_ability_image_is_public_and_readonly(hosted, tmp_path, monkeypatch):
    cache = tmp_path / "catalog.sqlite3"
    refresh_catalog(cache, fetch=IconFiles())
    original = cache.read_bytes()
    app = create_hosted_app(hosted, public_free_tier=True, catalog_path=cache)
    prefix = "/v1/catalog/images/spells/90.10.1/"
    with _client(app) as client, monkeypatch.context() as watch:
        watch.setattr(psycopg.Connection, "execute", lambda *_a, **_kw: pytest.fail("Postgres read or write"))
        response = client.get(prefix + "Wukong_P.png")
        assert response.status_code == 200 and response.content == icon()
        assert response.headers["cache-control"] == "public, max-age=31536000, immutable"
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["content-type"] == "image/png"
        assert "img-src 'self' data: blob:" in response.headers["content-security-policy"]
        for name in ("missing.png", "_invalid.png"):
            missing = client.get(prefix + name)
            assert missing.status_code == 404 and "immutable" not in missing.headers.get("cache-control", "")
    assert cache.read_bytes() == original


def test_forge_provider_must_include_server_diff(local, real_catalog, patch_facts, monkeypatch):
    client, wire = local
    client.app.state.copilot.store.catalog_path = DEFAULT_CACHE
    champion = patch_facts["cached_diff"]["changes"][0]
    diff = SimpleNamespace(status="ready", from_version="16.23.1", to_version="16.24.1",
                           cached_versions=["16.23.1", "16.24.1"],
                           champions=[SimpleNamespace(champion_id="Nocturne", model_dump=lambda: champion)])
    monkeypatch.setattr(copilot_service, "read_catalog_patch_diff", lambda *a, **kw: diff)
    context = dict(ally_slots=[dict(champion_id=cid, champion_name=cid, role=role)
                              for cid, role in [("Rumble", "TOP"), ("Nocturne", "JUNGLE")]])
    for claim in ("Check lane priority first.", "Nocturne gained attack speed this patch.",
                  "Nocturne lost armor this patch.", "Nocturne was nerfed."):
        wire.reply = claim
        result = client.post("/v1/copilot/chat", headers=HEADER, json=dict(
            mode="byok", provider="gemini", forge_context=context,
            messages=[dict(role="user", content="Check this Forge lineup and cooldowns.")])).json()
        text = result["reply"]
        valid = claim.startswith("Check")
        assert (claim in text) == valid
        assert (result["grounding_status"] == "VERIFIED") == valid
        assert len(text) <= 1200 and "16.23.1" in text and "16.24.1" in text
        for required in ("Rumble · unchanged", "Nocturne · changed", "4.2 → 4.6", "1.55 → 2.05",
                         "Rumble · Q CD", "Nocturne · Q CD"):
            assert required in text


@pytest.mark.parametrize("prompt,advice", [
    (L03, "Poppy W can stop Jarvan IV's EQ."),
    (L04, "\u041f\u0440\u043e\u0432\u0435\u0440\u044c\u0442\u0435 \u0440\u0430\u043d\u0433."),
    (L05, "스킬 레벨을 확인하세요."),
])
def test_kit_supplement(local, real_catalog, prompt, advice):
    client, wire = local
    client.app.state.copilot.store.catalog_path = DEFAULT_CACHE
    wire.reply = advice
    for provider in ("gemini", None):
        result = ask(client, None, prompt, provider=provider)
        assert result["grounding_status"] == "VERIFIED"
        text = result["reply"]
        assert (advice in text) == bool(provider)
        assert len(text) < 1050
        for line in ("Poppy · W CD 20/18/16/14/12s", "Jarvan IV · E CD 12/11.5/11/10.5/10s",
                     "Jarvan IV · Q CD 10/9/8/7/6s", "Dragon Strike"):
            assert line in text


@pytest.mark.parametrize("name,slot,raw", [("Nocturne", "W", "20"), ("Aatrox", "Q", "25000"), ("Gwen", "W", "0")])
def test_unverified_reach(local, real_catalog, name, slot, raw):
    client, wire = local
    client.app.state.copilot.store.catalog_path = DEFAULT_CACHE
    prompt = f"Show {name} {slot} cooldown and range."
    for provider in ("gemini", None):
        result = ask(client, None, prompt, provider=provider)
        line, = [line for line in result["reply"].splitlines() if f"{name} · {slot} CD" in line]
        assert "Reach unverified" in line and f"range {raw}" not in line
    wire.reply = f"{name} {slot} range {raw}."
    rejected = ask(client, None, prompt, provider="gemini")
    assert rejected["fallback_code"] == "REPLY_UNVERIFIED" and wire.reply not in rejected["reply"]


def test_meta_qualitative_advice_and_scope(local, tmp_path):
    client, wire = local
    service = client.app.state.copilot
    service.kb = KbService(navigation_kb(tmp_path))
    question = "Which jungle champions are the top meta picks in pro play right now?"
    facts = service._evidence(None, question)[0]
    wire.reply = "Check lane priority before committing to an invade."
    answer = ask(client, None, question, provider="gemini")
    assert answer["grounding_status"] == "VERIFIED" and wire.reply in answer["reply"]
    assert facts["meta"]["scope_label"] in answer["reply"] and "sample" in answer["reply"]
    for row in facts["meta_by_role"]["JUNGLE"][:3]:
        assert f"{row['name']} {row['presence_pct']} presence ({row['games']} games)" in answer["reply"]
    wire.reply = "Invented jungle presence 97.8%."
    answer = ask(client, None, question, provider="gemini")
    assert answer["fallback_code"] == "REPLY_UNVERIFIED" and wire.reply not in str(answer)
    count = len(wire.calls)
    for question in ("Show M01 and Yasuo Challenger SoloQ win rate.", "Patch 27.99 Worlds Finals win rate for Faker's Azir"):
        answer = ask(client, None, question, provider="gemini")
        assert answer["fallback_code"] == "UNAVAILABLE_SCOPE" and not answer["proposed_actions"]
    assert len(wire.calls) == count


@pytest.mark.parametrize("model", ["gemini-3.5-flash-lite", "gemini-3.8-flash", "gpt-4o"])
def test_voice_settings(local, model):
    client, wire = local
    provider = "gemini" if model.startswith("gemini") else "openai"
    response = client.post("/v1/copilot/transcribe", headers=HEADER, json=dict(AUDIO, provider=provider, model=model))
    assert response.status_code == 200
    body = wire.calls[-1][2]
    if provider == "gemini":
        config = json.loads(body)["generationConfig"]
        assert config["temperature"] == 0
        assert "thinkingConfig" not in config
        assert wire.calls[-1][0].endswith("/gemini-3.5-flash-lite:generateContent")
    else:
        prompt = body.split(b'name="prompt"\r\n\r\n')[1].split(b"\r\n")[0]
        assert len(prompt) <= 180
        for term in (b"B1-R5", b"prio", b"weakside", b"Voidgrubs", b"Atakhan", b"K'Sante", b"Kai'Sa",
                     b"Shojin", b"Zhonya's", b"Jak'Sho"):
            assert term in prompt
