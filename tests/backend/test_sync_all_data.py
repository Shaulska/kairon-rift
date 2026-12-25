"""The opt-in synchronizer falls back to private last-good source caches."""
from __future__ import annotations

from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import threading

import pytest

from rift_oracle.adapters.kb.leaguepedia_sync import LeaguepediaCargoClient
from scripts.sync_all_data import _ddragon_patch, _merge_cargo_records, _outside_repository, _refresh_cargo, parse_args


def test_leaguepedia_network_failure_keeps_previous_cache_bytes(tmp_path):
    cache_path = tmp_path / "leaguepedia" / "cargo_cache.json"
    cache_path.parent.mkdir()
    cached_payload = {
        "schema_version": "1.0",
        "source": "Leaguepedia Cargo API",
        "license": "CC BY-SA 3.0",
        "records": [{"GameId": "last-good", "DateTime UTC": "2026-12-01T00:00:00Z"}],
    }
    cache_path.write_text(json.dumps(cached_payload), encoding="utf-8")
    before = cache_path.read_bytes()
    server = HTTPServer(("127.0.0.1", 0), None)
    port = server.server_port
    server.server_close()

    class Args:
        leaguepedia_url = f"http://127.0.0.1:{port}/api.php"
        rate_limit_seconds = 0.0
        max_pages = 1
        leaguepedia_limit = 10
        page_size = 10

    records, status = _refresh_cargo(Args(), tmp_path)

    assert [record["GameId"] for record in records] == ["last-good"]
    assert records[0]["_kairon_retrieved_at_utc"]
    assert status["status"] == "FAILED"
    assert cache_path.read_bytes() == before


def test_sync_cli_defaults_to_two_second_rate_limit_and_rejects_fast_requests():
    assert parse_args([]).rate_limit_seconds == 2.0
    with pytest.raises(SystemExit):
        parse_args(["--rate-limit-seconds", "0.5"])


def test_sync_output_cannot_be_created_inside_repository():
    from scripts.sync_all_data import ROOT

    with pytest.raises(ValueError, match="outside the Git repository"):
        _outside_repository(ROOT / "temporary-local-data")


def test_ddragon_edition_lookup_uses_unpadded_provider_patch():
    assert _ddragon_patch("26.01") == "16.1"
    assert _ddragon_patch("26.24") == "16.24"


def test_source_correction_does_not_replace_first_observed_game_record():
    cached = [{
        "GameId": "leaguepedia-series_1",
        "Patch": "26.24",
        "DraftWinner": "1",
        "_kairon_retrieved_at_utc": "2026-12-01T00:00:00Z",
    }]
    incoming = [
        {"GameId": "leaguepedia-series_1", "Patch": "26.24", "DraftWinner": "2"},
        {"GameId": "leaguepedia-series_2", "Patch": "26.24", "DraftWinner": "1"},
    ]

    records, new_records, corrections_detected = _merge_cargo_records(
        cached,
        incoming,
        "2026-12-25T00:00:00Z",
    )

    assert new_records == 1
    assert corrections_detected == 1
    assert records[0]["DraftWinner"] == "1"
    assert records[0]["_kairon_retrieved_at_utc"] == "2026-12-01T00:00:00Z"
    assert records[1]["_kairon_retrieved_at_utc"] == "2026-12-25T00:00:00Z"


def test_leaguepedia_rate_limit_retry_honors_bounded_retry_after():
    attempts = 0
    waits = []

    class RateLimitHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            nonlocal attempts
            attempts += 1
            body = {"error": {"code": "ratelimited", "retry_after": 3}} if attempts == 1 else {"cargoquery": []}
            raw = json.dumps(body).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), RateLimitHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        client = LeaguepediaCargoClient(
            base_url=f"http://127.0.0.1:{server.server_port}/api.php",
            rate_limit_seconds=0.0,
            max_retries=1,
            max_pages=1,
            sleeper=waits.append,
        )
        result = client.sync(limit=1, page_size=1)
        assert result["pages_fetched"] == 1
        assert result["admitted_count"] == 0
        assert attempts == 2
        assert waits == [3]
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)