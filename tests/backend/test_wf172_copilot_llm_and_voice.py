"""Fictional coaching data, isolated PostgreSQL and in-process provider doubles only."""
import base64
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import json
import socket
from time import monotonic

from fastapi.testclient import TestClient
import psycopg
from psycopg import sql
import pytest

from rift_oracle import copilot_llm as llm
from rift_oracle.adapters.riot_catalog import refresh_catalog
from rift_oracle.app import create_app
from rift_oracle.copilot_models import MAX_AUDIO
from rift_oracle.domain import DomainError
from rift_oracle.hosted import create_hosted_app
from rift_oracle.hosted_store import migrate
from tests.backend.test_pr5_hosted_service import (
    _client, _complete_draft_and_activate, _isolated_hosted_db, _provision_and_onboard_teams,
)
from tests.backend.test_wf170_hosted_security import COPILOT_STAFF, _workspace
from tests.backend.test_wf171_champion_kits_and_tactical_ruleset import FullFiles

ROOT = "/v1/copilot/"
KEY = "sk-fictional-tab-only"
HEADER = {"X-Kairon-LLM-Key": KEY}
CHAT = {"messages": [{"role": "user", "content": "Check Baron timing"}]}
AUDIO = {"audio_base64": base64.b64encode(b"\0\0\0\x18ftyp" + bytes(120)).decode(), "mime_type": "audio/mp4", "provider": "openai", "mode": "byok"}


class ProviderDouble:
    def __init__(self):
        self.calls = []
        self.reply = "Check the pit timer before committing vision."
        self.status = 200
        self.statuses = []
        self.deadlines = []
        self.methods = []

    def __call__(self, method, url, headers, data, deadline):
        self.methods.append(method)
        self.deadlines.append(deadline)
        status = self.statuses.pop(0) if self.statuses else self.status
        self.calls.append((url, headers, data, round(deadline - monotonic())))
        if status == 0:
            raise TimeoutError(KEY)
        if method == "GET":
            body = {"id": url.rsplit("/", 1)[-1], "description": self.reply}
        elif "generateContent" in url:
            body = {"candidates": [{"content": {"parts": [{"thought": True, "text": "private"}, {"text": self.reply}]}}]}
        elif url.endswith("/messages"):
            body = {"content": [{"type": "thinking", "thinking": "private"}, {"type": "text", "text": self.reply}]}
        elif url.endswith("/transcriptions"):
            body = {"text": self.reply}
        else:
            body = {"choices": [{"message": {"content": self.reply}}]}
        return status, json.dumps(body).encode()


@pytest.fixture(autouse=True)
def no_external_provider(monkeypatch):
    monkeypatch.delenv("RIFT_DEMO_AI_DAILY_LIMIT", raising=False)
    for suffix in ("PROVIDER", "MODEL", "FALLBACK_MODEL", "API_KEY", "DAILY_LIMIT"):
        monkeypatch.delenv("KAIRON_DEMO_LLM_" + suffix, raising=False)

    def deny(*args, **kwargs):
        pytest.fail("Unexpected provider connection")
    monkeypatch.setattr(socket, "create_connection", deny)


@pytest.fixture
def local(postgres, tmp_path):
    app = create_app(postgres.get_uri(), catalog_path=tmp_path / "cache")
    with TestClient(app, base_url="https://testserver") as client:
        app.state.copilot.transport = ProviderDouble()
        yield client, app.state.copilot.transport


@pytest.fixture
def hosted(postgres, tmp_path, monkeypatch):
    monkeypatch.setenv("KAIRON_DEMO_LLM_PROVIDER", "openai")
    monkeypatch.setenv("KAIRON_DEMO_LLM_API_KEY", "demo-fictional-secret")
    with _isolated_hosted_db(postgres.get_uri(), tmp_path) as cfg:
        migrate(cfg)
        app = create_hosted_app(cfg, public_free_tier=True)
        clients = _provision_and_onboard_teams(cfg, app)
        provider = ProviderDouble()
        service = app.state.copilot
        service.transport = provider
        service.demo = replace(service.demo, transport=provider)
        try:
            yield cfg, clients["coach_a"], clients["coach_b"], provider
        finally:
            for client in clients.values():
                client.close()


@pytest.mark.parametrize("free", [True, False])
def test_staff_only(postgres, tmp_path, free):
    with _isolated_hosted_db(postgres.get_uri(), tmp_path) as cfg:
        migrate(cfg)
        with _client(create_hosted_app(cfg, public_free_tier=free)) as client:
            for method, path in COPILOT_STAFF:
                assert client.request(method, path).status_code == 401


def test_tenant_before_network_or_quota(hosted):
    _, a, b, provider = hosted
    wid = _workspace(b)["workspace_id"]
    for route, body in (("chat", CHAT), ("transcribe", AUDIO)):
        r = a.post(ROOT + route, json=dict(body, workspace_id=wid, mode="demo"))
        assert r.status_code == 404
    assert a.get(ROOT + "status").json()["demo_remaining_today"] == 25
    assert not provider.calls


def test_quota_concurrent_cap_byok_and_voice(hosted):
    _, a, b, provider = hosted
    def ask(_):
        return a.post(ROOT + "chat", json=CHAT)
    assert a.post(ROOT + "transcribe", json=dict(AUDIO, mode="demo")).status_code == 200
    with ThreadPoolExecutor(max_workers=2) as pool:
        replies = list(pool.map(ask, range(25)))
    assert sum(r.status_code == 200 for r in replies) == 24
    denied, = [r for r in replies if r.status_code == 429]
    assert denied.json()["error"]["code"] == "DEMO_QUOTA_EXCEEDED"
    assert len(provider.calls) == 25
    assert b.post(ROOT + "chat", json=dict(CHAT, provider="openai"), headers=HEADER).json()["mode_used"] == "byok"
    assert b.get(ROOT + "status").json()["demo_remaining_today"] == 25
    assert a.get(ROOT + "status").json()["demo_remaining_today"] == 0
    assert a.post(ROOT + "chat", json=dict(CHAT, mode="deterministic")).status_code == 200
    assert a.post(ROOT + "transcribe", json=dict(AUDIO, mode="demo")).status_code == 429


@pytest.mark.parametrize(("limit", "expected"), [("201", 200), ("0", 0), ("oops", 0)])
def test_quota_configuration(monkeypatch, limit, expected):
    monkeypatch.setenv("KAIRON_DEMO_LLM_PROVIDER", "gemini")
    monkeypatch.setenv("KAIRON_DEMO_LLM_API_KEY", "fictional")
    monkeypatch.setenv("KAIRON_DEMO_LLM_DAILY_LIMIT", limit)
    assert create_app("unused").state.copilot.limit == expected


def test_byok_secret_hygiene(hosted, caplog):
    cfg, a, _, provider = hosted
    for status, expected in ((401, 400), (403, 400), (429, 429), (0, 424), (200, 424)):
        provider.reply = "Bearer " + KEY
        provider.status = status
        r = a.post(ROOT + "test", headers=HEADER, json={"provider": "openai"})
        assert r.status_code == expected
        assert KEY not in r.text and KEY not in str(r.headers)
        assert provider.calls[-1][2] is None
    r = a.post(ROOT + "test", json={"provider": "openai", "api_key": KEY})
    assert r.status_code == 422 and KEY not in r.text
    r = a.post(ROOT + "chat", headers=HEADER, json=dict(CHAT, provider="openai"))
    assert r.json()["grounding_status"] == "FALLBACK_DETERMINISTIC" and KEY not in r.text
    assert KEY not in caplog.text and "demo-fictional-secret" not in a.get(ROOT + "status").text
    with psycopg.connect(cfg.url) as db:
        tables = db.execute("SELECT schemaname, tablename FROM pg_tables WHERE schemaname IN ('public','hosted')").fetchall()
        for schema, table in tables:
            query = sql.SQL("SELECT to_jsonb(t)::text FROM {} t").format(sql.Identifier(schema, table))
            assert all(KEY not in row[0] and "demo-fictional-secret" not in row[0] for row in db.execute(query))


MODELS = {
    "gemini": ["gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-4-neon"],
    "anthropic": ["claude-sonnet-5-6", "claude-haiku-5-5", "claude-opus-5-6"],
    "openai": ["gpt-5.4-mini", "gpt-5.4", "gpt-4.1-mini"],
}


def test_provider_allowlist(local):
    client, provider = local
    status = client.get(ROOT + "status").json()
    assert "allow_local_base_url" not in status
    assert status["supported_providers"] == [
        dict(provider=name, default_model=models[0], suggested_models=models, supports_stt=name != "anthropic")
        for name, models in MODELS.items()
    ]
    for route, valid in (("test", {"provider": "openai"}), ("chat", CHAT), ("transcribe", AUDIO)):
        for invalid in ({"provider": "openrouter"}, {"provider": "openai_compatible"},
                        {"base_url": "https://example.org"}, {"base_url": "http://127.0.0.1"}):
            r = client.post(ROOT + route, headers=HEADER, json={**valid, **invalid})
            assert r.status_code == 422 and KEY not in r.text
    assert not provider.calls


@pytest.mark.parametrize("name", MODELS)
def test_model_validation(local, name):
    client, provider = local
    for model in ("a..b", "a/b", "a:b", "a?b", "a#b", "a%b", "a@b", "a b", "a\nb", "a\n", "x" * 129,
                  "sk-fake", "SK-fake", "AIzaTest", "BearerToken", KEY, ""):
        for route, valid in (("test", {}), ("chat", CHAT), ("transcribe", AUDIO)):
            r = client.post(ROOT + route, headers=HEADER, json=dict(valid, provider=name, model=model))
            assert r.status_code == 422 and KEY not in r.text
        with pytest.raises(DomainError) as exc:
            llm.Provider.configure(name, model, KEY)
        assert exc.value.code == "INVALID_MODEL"
    assert not provider.calls


def test_ssrf_dns_mixed_and_pinned(monkeypatch):
    answers = ["93.184.216.34", "169.254.169.254"]
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **kw: [(0, 0, 0, "", (ip, 443)) for ip in answers])
    service = llm.Provider.configure("openai", "model", KEY)
    with pytest.raises(DomainError, match="unavailable"):
        service.verify()
    answers.pop()
    connections = []
    def record(target, *args, **kwargs):
        connections.append(target)
        raise TimeoutError
    monkeypatch.setattr(socket, "create_connection", record)
    with pytest.raises(DomainError, match="unavailable"):
        service.verify()
    assert connections == [("93.184.216.34", 443)]


@pytest.mark.parametrize(("status", "size"), [(302, 0), (200, 512 * 1024 + 1)])
def test_ssrf_redirect_and_response_bound(status, size):
    calls = []
    def transport(*args):
        calls.append(args)
        return status, b" " * size
    provider = llm.Provider.configure("openai", None, KEY, transport)
    with pytest.raises(DomainError, match="unavailable"):
        provider.verify()
    assert len(calls) == 1


@pytest.mark.parametrize("raw", [b"[]", b"invalid", b"null", b'{"bad":NaN}', b'{"key":"sk-fake"}'])
def test_bad_metadata(raw):
    provider = llm.Provider.configure("gemini", None, KEY, lambda *_: (200, raw))
    with pytest.raises(DomainError, match="unavailable"):
        provider.verify()


@pytest.mark.parametrize(("name", "base", "auth"), [
    ("openai", "https://api.openai.com/v1", {"Authorization": "Bearer " + KEY}),
    ("gemini", "https://generativelanguage.googleapis.com/v1beta", {"x-goog-api-key": KEY}),
    ("anthropic", "https://api.anthropic.com/v1", {"x-api-key": KEY, "anthropic-version": "2023-06-01"}),
])
def test_metadata_wire(local, name, base, auth):
    client, provider = local
    model = MODELS[name][-1]
    provider.reply = '{"ok":true}'
    for status, expected, code in (
        (200, 200, None), (401, 400, "PROVIDER_AUTH_FAILED"), (403, 400, "PROVIDER_AUTH_FAILED"),
        (404, 400, "INVALID_MODEL"), (429, 429, "PROVIDER_RATE_LIMITED"), (302, 424, "PROVIDER_UNAVAILABLE"),
        (500, 424, "PROVIDER_OVERLOADED"), (0, 424, "PROVIDER_TIMEOUT"),
    ):
        provider.status = status
        r = client.post(ROOT + "test", headers=HEADER, json={"provider": name, "model": model})
        assert r.status_code == expected and KEY not in r.text
        index = -1 if code else -2
        assert provider.methods[index] == "GET"
        assert provider.calls[index] == (base + "/models/" + model, auth, None, 10)
        result = r.json()
        assert result["failure_code"] == code
        assert result["ok"] == result["credentials_ok"] == result["generation_ok"] == (code is None)
        if not code:
            assert provider.methods[-1] == "POST"
            assert result["model"] == model and result["provider"] == name
            assert "generation verified" in result["detail"] and result["latency_ms"] >= 0
    assert len(provider.calls) == 9


@pytest.mark.parametrize(("name", "model"), [
    ("openai", None), ("openai", "gpt-4.1-mini"), ("gemini", None), ("anthropic", None),
    ("anthropic", "claude-haiku-5-5"), ("anthropic", "claude-opus-5-6"), ("anthropic", "custom-id"),
])
def test_reasoning_chat_wire(local, name, model):
    client, provider = local
    r = client.post(ROOT + "chat", json=dict(CHAT, provider=name, model=model, mode="byok"), headers=HEADER)
    assert r.json()["reply"] == provider.reply and provider.methods == ["POST"]
    url, headers, data, timeout = provider.calls[0]
    assert timeout == 25 and KEY.encode() not in data and KEY in str(headers)
    args = json.loads(data)
    assert "temperature" not in args
    if name == "gemini":
        assert url.endswith("/models/gemini-3.5-flash-lite:generateContent")
        assert args["generationConfig"] == {"maxOutputTokens": 4096, "responseMimeType": "application/json"}
    else:
        assert args["model"] == (model or MODELS[name][0])
        if name == "anthropic":
            assert args["max_tokens"] == 4096
            if model is None:
                assert args["output_config"] == {"effort": "medium"}
            else:
                assert "output_config" not in args
        else:
            assert "max_tokens" not in args and args["max_completion_tokens"] == 4096
    for term in ("MODEL_NOT_ADMITTED", "SCRIM_FEED_NOT_PROVISIONED", "PA37", "G4"):
        assert term.encode() in data


def test_openai_text_blocks_only():
    parts = [{"type": "reasoning", "text": "private"}, {"type": "text", "text": "visible"}]
    raw = json.dumps({"choices": [{"message": {"content": parts}}]}).encode()
    provider = llm.Provider.configure("openai", None, KEY, lambda *_: (200, raw))
    assert provider.chat("system", [], monotonic() + 25) == "visible"


@pytest.mark.parametrize("reply", [
    "You win with 75% probability.", "I have locked your draft.", "Plan activated.", "Enemy jungler is near Baron.",
    "Scrim data confirms this.", "Wait 9823 seconds.",
])
def test_unsupported_claims_withheld(local, reply):
    client, provider = local
    provider.reply = reply
    r = client.post(ROOT + "chat", json=dict(CHAT, provider="openai"), headers=HEADER)
    assert r.json()["grounding_status"] == "FALLBACK_DETERMINISTIC" and reply not in r.text


def test_offline_and_timeout(local):
    client, provider = local
    status = client.get(ROOT + "status").json()
    assert not status["demo_enabled"]
    r = client.post(ROOT + "chat", json=CHAT)
    assert r.json()["mode_used"] == "deterministic" and "Baron" in r.json()["reply"]
    assert not provider.calls
    provider.status = 0
    r = client.post(ROOT + "chat", json=dict(CHAT, provider="openai"), headers=HEADER)
    assert r.json()["grounding_status"] == "FALLBACK_DETERMINISTIC"
    for messages in ([], CHAT["messages"] * 13, [{"role": "user", "content": "x" * 2001}]):
        assert client.post(ROOT + "chat", json={"messages": messages}).status_code == 422


def test_grounding_workspace_and_kit(local):
    client, provider = local
    state = _complete_draft_and_activate(client, _workspace(client))
    cache = client.app.state.store.catalog_path
    refresh_catalog(cache, fetch=FullFiles(), require_kits=True)
    refresh_catalog(cache, patch="90.9", fetch=FullFiles(), require_kits=True)
    body = dict(CHAT, workspace_id=state["workspace_id"], context_id=state["context_ref"]["immutable_context_id"])
    assert client.post(ROOT + "chat", json=body).json()["mode_used"] == "deterministic"
    assert not provider.calls
    body.update(provider="openai", messages=[{"role": "user", "content": "Wukong cooldowns"}])
    assert client.post(ROOT + "chat", json=body, headers=HEADER).status_code == 200
    prompt = json.loads(provider.calls[-1][2])["messages"][-1]["content"]
    for term in ("Pine", "Ember", "active_series_plan", "27.01", "picks", "fearless", "VOIDGRUBS",
                 "cooldown", "130/105/80", "90.10.1", "90.9.1"):
        assert term in prompt
    assert "Kira" not in prompt
    assert client.post(ROOT + "chat", json=dict(body, context_id="stale"), headers=HEADER).status_code == 409
    assert client.get("/v1/workspaces/" + state["workspace_id"] + "/snapshot").json()["context_ref"] == state["context_ref"]


@pytest.mark.parametrize("name", ["openai", "gemini"])
def test_transcribe_wire_limits_and_hint(local, name):
    client, provider = local
    provider.reply = "Rotate to Herald."
    audio = base64.b64encode(b"\x1a\x45\xdf\xa3" + bytes(MAX_AUDIO - 4)).decode()
    body = dict(AUDIO, provider=name, audio_base64=audio, mime_type="audio/webm")
    r = client.post(ROOT + "transcribe", json=body, headers=HEADER)
    assert r.status_code == 200 and r.json()["transcript"] == provider.reply
    url, headers, data, timeout = provider.calls[0]
    assert timeout == 20 and KEY.encode() not in data and b"Voidgrubs" in data and b"river priority" in data
    if name == "gemini":
        assert json.loads(data)["generationConfig"] == {"maxOutputTokens": 1024, "temperature": 0}
        assert json.loads(data)["contents"][0]["parts"][1]["inlineData"]["data"] == audio
    else:
        assert b"gpt-4o-mini-transcribe" in data and "multipart" in headers["Content-Type"]
    for invalid in (dict(audio_base64=audio + "AAAA"), dict(mime_type="video/webm"), dict(audio_base64="!!!!")):
        assert client.post(ROOT + "transcribe", json=dict(body, **invalid), headers=HEADER).status_code == 422
    assert len(provider.calls) == 1


def test_byok_tls_required_and_no_body_credentials(local):
    client, provider = local
    r = client.post("http://testserver" + ROOT + "test", headers=HEADER, json={"provider": "openai"})
    assert r.status_code == 400 and r.json()["error"]["code"] == "TLS_REQUIRED"
    body = {"messages": [{"role": "user", "content": KEY}], "provider": "openai"}
    r = client.post(ROOT + "chat", headers=HEADER, json=body)
    assert r.status_code == 400 and KEY not in r.text and not provider.calls


def test_quota_demo_cannot_be_redirected(hosted):
    cfg, a, _, provider = hosted
    body = dict(CHAT, mode="demo", provider="openai_compatible", model="other", base_url="https://gateway.test")
    assert a.post(ROOT + "chat", json=body).status_code == 422
    assert not provider.calls
    body = dict(CHAT, mode="demo", provider="anthropic", model="other")
    r = a.post(ROOT + "chat", json=body)
    assert r.status_code == 200
    url, headers, data, _ = provider.calls[0]
    assert url == "https://api.openai.com/v1/chat/completions"
    assert json.loads(data)["model"] == "gpt-5.4-mini" and "demo-fictional-secret" in headers["Authorization"]
    assert a.post(ROOT + "chat", json=body, headers=HEADER).status_code == 400
    with psycopg.connect(cfg.url) as db:
        db.execute("UPDATE rift_copilot_quota SET quota_day='2000-01-01'")
    assert a.get(ROOT + "status").json()["demo_remaining_today"] == 25
    assert "allow_local_base_url" not in a.get(ROOT + "status").json()


@pytest.mark.parametrize(("route", "body"), [("chat", CHAT), ("transcribe", AUDIO)])
@pytest.mark.parametrize(("first_status", "retry_status"), [(429, 200), (429, 429), (503, 200), (0, 200), (503, 503)])
def test_demo_retry_costs_one(postgres, tmp_path, monkeypatch, route, body, first_status, retry_status):
    monkeypatch.setenv("KAIRON_DEMO_LLM_PROVIDER", "gemini")
    monkeypatch.setenv("KAIRON_DEMO_LLM_API_KEY", "demo-secret")
    monkeypatch.setenv("KAIRON_DEMO_LLM_MODEL", "gemini-3.8-flash")
    monkeypatch.setenv("KAIRON_DEMO_LLM_FALLBACK_MODEL", "gemini-3.5-flash-lite")
    with _isolated_hosted_db(postgres.get_uri(), tmp_path) as cfg:
        app = create_app(cfg.url)
        service = app.state.copilot
        wire = ProviderDouble()
        wire.statuses = [first_status, retry_status]
        service.demo = replace(service.demo, transport=wire)
        service.demo_fallback = replace(service.demo_fallback, transport=wire)
        with TestClient(app, base_url="https://testserver") as client:
            r = client.post(ROOT + route, json=dict(body, mode="demo"))
            retried = first_status == 503
            expected = retry_status if retried else first_status
            if expected in (0, 503):
                code = "PROVIDER_OVERLOADED" if expected else "PROVIDER_TIMEOUT"
                if route == "chat":
                    assert r.status_code == 200 and r.json()["mode_used"] == "deterministic"
                    assert r.json()["fallback_code"] == code
                else:
                    assert r.status_code == 424 and r.json()["error"]["code"] == code
            elif expected == 429:
                assert r.status_code == 429 and r.json()["error"]["code"] == "PROVIDER_RATE_LIMITED"
                assert "Server Demo" in r.json()["error"]["message"]
            else:
                assert r.status_code == 200
                assert r.json()["reply" if route == "chat" else "transcript"] == wire.reply
            charged = int(expected == 200)
            assert client.get(ROOT + "status").json()["demo_remaining_today"] == 25 - charged
            with service.store.connect() as db:
                assert db.execute("SELECT used_count FROM rift_copilot_quota").fetchall() == [(charged,)]
            assert wire.methods == ["POST"] * (1 + retried)
            assert wire.calls[0][3] == (28 if route == "chat" else 20)
            assert wire.deadlines[-1] == wire.deadlines[0]
            for call, model in zip(wire.calls, reversed(MODELS["gemini"][:2])):
                assert call[0].endswith("/models/" + model + ":generateContent")
                assert call[1]["x-goog-api-key"] == "demo-secret"
            if retried:
                first, second = (json.loads(call[2])["generationConfig"] for call in wire.calls)
                assert first["thinkingConfig"] == {"thinkingLevel": "low"} and "thinkingConfig" not in second
            wire.statuses.clear()
            wire.status = 429
            service.transport = wire
            r = client.post(ROOT + route, json=dict(body, mode="byok", provider="gemini"), headers=HEADER)
            assert r.status_code == 429 and len(wire.calls) == 2 + retried
            assert client.get(ROOT + "status").json()["demo_remaining_today"] == 25 - charged


@pytest.mark.parametrize("fallback", ["", "gpt-5.4-mini", "bad/path"])
def test_missing_or_invalid_fallback(hosted, fallback, monkeypatch):
    monkeypatch.setenv("KAIRON_DEMO_LLM_FALLBACK_MODEL", fallback)
    service = create_app("unused").state.copilot
    assert service.demo is not None and service.demo_fallback is None
    _, client, _, wire = hosted
    wire.status = 429
    assert client.post(ROOT + "chat", json=CHAT).status_code == 429
    assert len(wire.calls) == 1


def test_anthropic_chat_and_demo_voice(hosted):
    _, client, _, wire = hosted
    chat = dict(CHAT, mode="byok", provider="anthropic")
    audio = dict(AUDIO, mode="demo")
    assert client.post(ROOT + "chat", json=chat, headers=HEADER).json()["provider"] == "anthropic"
    assert client.post(ROOT + "transcribe", json=audio, headers=HEADER).status_code == 400
    r = client.post(ROOT + "transcribe", json=audio)
    assert r.json()["stt_mode"] == "demo" and r.json()["provider"] == "openai"
    assert client.get(ROOT + "status").json()["demo_remaining_today"] == 24
    claude, voice = wire.calls
    assert claude[1]["x-api-key"] == KEY and "demo-fictional-secret" not in str(claude)
    assert KEY not in str(voice) and voice[1]["Authorization"] == "Bearer demo-fictional-secret"
