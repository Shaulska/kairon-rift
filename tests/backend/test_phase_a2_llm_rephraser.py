from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from threading import Thread
import time

from fastapi.testclient import TestClient
import pytest

from rift_oracle.app import create_app
from rift_oracle.llm_rephraser import resolve_rephraser, UnavailableRephraser
from test_stage06_strategic_agent import _create_workspace, _ask_body, _advance_to_replay


@pytest.fixture
def provider(monkeypatch):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            server.calls.append((self.path, self.headers, body))
            answer = server.answer
            if answer == "timeout":
                time.sleep(.7)
                return
            if answer in ("redirect", "error"):
                self.send_response(307 if answer == "redirect" else 503)
                self.send_header("Location", "/unexpected")
                self.end_headers()
                return
            self.send_response(200)
            self.end_headers()
            if answer == "malformed":
                self.wfile.write(b"{")
            else:
                result = ({"choices": [{"message": {"content": answer}}]} if "messages" in body
                          else {"candidates": [{"content": {"parts": [{"text": answer}]}}]})
                self.wfile.write(json.dumps(result).encode())

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        server.calls = []
        server.answer = "Check the remaining draft pool."
        monkeypatch.setenv("RIFT_LLM_PROVIDER", "openai_compatible")
        monkeypatch.setenv("RIFT_LLM_BASE_URL", f"http://127.0.0.1:{server.server_port}")
        monkeypatch.setenv("RIFT_LLM_MODEL", "test")
        monkeypatch.setenv("RIFT_LLM_API_KEY", "private-test-key")
        monkeypatch.setenv("RIFT_LLM_TIMEOUT_SECONDS", "0")
        thread = Thread(target=server.serve_forever, args=(.01,))
        thread.start()
        try:
            yield server
        finally:
            server.shutdown()
            thread.join()


def ask(client, state, question="Why did the draft pool change?", **kwargs):
    response = client.post(f"/v1/workspaces/{state['workspace_id']}/agent/ask",
                           json=_ask_body(state, question, **kwargs))
    assert response.status_code == 200
    assert "private-test-key" not in response.text
    return response.json()


@pytest.mark.parametrize("kind", ["openai_compatible", "gemini"])
def test_headers_grounding_and_abstain(postgres, provider, monkeypatch, kind):
    monkeypatch.setenv("RIFT_LLM_PROVIDER", kind)
    with TestClient(create_app(postgres.get_uri())) as client:
        state = _create_workspace(client)
        result = ask(client, state)
        assert result["verification"]["language_mode"] == "REPHRASED_VERIFIED"
        assert ask(client, state, "What is our exact win probability?")["status"].startswith("ABSTAIN_")
        (path, headers, body), = provider.calls
        if kind == "gemini":
            assert path == "/v1beta/models/test:generateContent"
            assert headers["x-goog-api-key"] == "private-test-key"
            data = json.loads(body["contents"][0]["parts"][0]["text"])
        else:
            assert path == "/chat/completions"
            assert headers["Authorization"] == "Bearer private-test-key"
            data = json.loads(body["messages"][1]["content"])
        assert set(data) == {"template_summary", "sections", "citations", "pool_basis",
                             "perspective_kind", "serving_admission"}
        assert all(set(c) == {"summary", "immutable_values"} for c in data["citations"])
        assert "private-test-key" not in str(body)


def test_pa20_ag09_ag18(postgres, provider, caplog):
    with TestClient(create_app(postgres.get_uri())) as client:
        state = _create_workspace(client)
        for answer in ("timeout", "error", "redirect", "malformed", " ", "x"*33000, "private-test-key",
                       "We have a 99% win probability.", "This is an officially verified tournament legal pool.",
                       "New rule-derived option: pick Lux."):
            provider.answer = answer
            count = len(provider.calls)
            result = ask(client, state)
            assert len(provider.calls) == count + 1
            assert result["verification"]["language_mode"] == "DETERMINISTIC_FALLBACK", answer[:50]
            assert result["verification"]["fallback_used"] and result["sections"] and result["citations"]
        provider.answer = "Telemetry shows confirmed enemy ward placement in river."
        result = ask(client, _advance_to_replay(client), "Why did the river timing window open?",
                     as_of_seconds=560, perspective={"kind": "TEAM", "team_id": "team-aurora"})
        assert result["verification"]["fallback_used"]
        prompt = str(provider.calls[-1][2])
        assert "OBSERVER_ONLY_REDACTED" in prompt
        assert "enemy_river_count" not in prompt and "ultimate_casts_observed" not in prompt
    assert "private-test-key" not in caplog.text


def test_configuration(postgres, provider, monkeypatch):
    assert resolve_rephraser().timeout == .5
    monkeypatch.setenv("RIFT_LLM_TIMEOUT_SECONDS", "50")
    assert resolve_rephraser().timeout == 15
    monkeypatch.delenv("RIFT_LLM_API_KEY")
    assert resolve_rephraser().timeout == 15
    for base in ("file:///tmp", "ftp://localhost", "http://remote.invalid", "https://user:pass@localhost",
                 "http://localhost?query", "http://localhost:99999"):
        monkeypatch.setenv("RIFT_LLM_BASE_URL", base)
        with pytest.raises(ValueError, match="configuration"):
            resolve_rephraser().rephrase(None)
    with TestClient(create_app(postgres.get_uri())) as client:
        assert ask(client, _create_workspace(client))["verification"]["fallback_used"]
    offline = UnavailableRephraser()
    assert resolve_rephraser(offline) is offline
    for value in ("", "disabled", "none"):
        monkeypatch.setenv("RIFT_LLM_PROVIDER", value)
        assert isinstance(resolve_rephraser(), UnavailableRephraser)
    assert not provider.calls
