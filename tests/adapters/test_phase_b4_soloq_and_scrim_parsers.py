"""Loopback-only transport, untrusted header and scrim ingress tests."""
from base64 import b64encode
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import socket
import struct
from threading import Thread

import pytest
from fastapi.testclient import TestClient

from rift_oracle.adapters.kb.riot_soloq import RiotMatchV5Client, RiotRateLimitError
from rift_oracle.app import create_app
from rift_oracle.scrim_models import ScrimImportRequest
from rift_oracle.scrim_parser import parse_scrim
from tests.backend.test_phase_b4_soloq_and_scrims import GRID, IMPORT, error

ROFL = dict(gameLength=1500123, gameVersion="27.1.20.1", statsJson=json.dumps([
    dict(TEAM="100", SKIN="C1", INDIVIDUAL_POSITION="TOP", WIN="Fail"),
    dict(TEAM="200", SKIN="C2", TEAM_POSITION="UTILITY", WIN="Win")]))
LCU = dict(gameVersion="27.1.1", gameDuration=1200, gameCreation=1798761600000, participants=[
    dict(teamId=100, championId=1, teamPosition="MIDDLE", win=True),
    dict(teamId=200, championName="C2", individualPosition="TOP", win=False)])


def header(offset=288, length=None, raw=None):
    data = json.dumps(ROFL).encode() if raw is None else raw
    prefix = bytearray(288)
    prefix[:6] = b"RIOT\0\0"
    struct.pack_into("<HII", prefix, 262, 288, offset, len(data) if length is None else length)
    return b64encode(prefix+data+b"unused").decode()


def test_formats():
    binary = parse_scrim(ScrimImportRequest(source_format="ROFL_HEADER", ally_side="RED", rofl_header_base64=header()))
    assert binary == parse_scrim(ScrimImportRequest(source_format="ROFL_HEADER", ally_side="RED", payload=ROFL))
    assert binary["outcome"] == "WIN" and binary["duration_s"] == 1500 and binary["played_at_utc"] is None
    assert binary["ally_picks"] == [dict(champion_id="C2", role="SUPPORT")]
    lcu = parse_scrim(ScrimImportRequest(source_format="LCU_JSON", ally_side="RED", payload=LCU))
    assert lcu["outcome"] == "LOSS" and lcu["enemy_picks"][0]["champion_id"] == "1"
    assert parse_scrim(ScrimImportRequest(**GRID))["patch_id"] == "27.01"


def test_malformed():
    # Invalid bodies must fail before opening PostgreSQL.
    client = TestClient(create_app("postgresql://127.0.0.1:1/unused"))
    error(client.post(IMPORT, content=b"x"*131073, headers={"content-type":"application/json"}),422,"INVALID_SCHEMA")
    for value in ("!", "A"+header()[1:], header(260), header(length=99999), header(raw=b"{"),
                  header(raw=b'{"x":1,"x":2}'), header()+("A"*88000)):
        error(client.post(IMPORT,json=dict(source_format="ROFL_HEADER",ally_side="BLUE",rofl_header_base64=value)),
              422,"INVALID_SCHEMA")
    for patch in (dict(ally_picks=[]),dict(enemy_picks=["c1"]),dict(duration_s=True),dict(note="x"*65536),
                  dict(ally_picks=[dict(champion_id=c,role="TOP") for c in ("A","B")]),
                  dict(ally_picks=list("ABCDEF")),dict(patch_id="27.0"),dict(played_at_utc="invalid")):
        error(client.post(IMPORT,json=GRID | dict(payload=GRID["payload"] | patch)),422,"INVALID_SCHEMA")
    for payload in (LCU | dict(gameVersion=None), LCU | dict(gameDuration=-1), LCU | dict(participants=[])):
        error(client.post(IMPORT,json=dict(source_format="LCU_JSON",ally_side="BLUE",payload=payload)),422,"INVALID_SCHEMA")
    error(client.post(IMPORT,content=json.dumps(GRID | dict(payload=GRID["payload"] | dict(x=float("inf")))),
                      headers={"content-type":"application/json"}),422,"INVALID_SCHEMA")


def test_riot_local(monkeypatch):
    key = "fictional-credential"
    requests, delays = [], []

    class Mock(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_GET(self):
            requests.append((self.path,self.headers.get("X-Riot-Token")))
            if self.path.endswith("/blocked") or len(requests) == 1:
                self.send_response(429)
                self.send_header("Retry-After","2")
                self.end_headers()
                return
            if self.path.endswith("/redirect"):
                self.send_response(302)
                self.send_header("Location","/second")
                self.end_headers()
                return
            if self.path.endswith("/huge"):
                raw = b"x"*262145
            elif self.path.startswith("/riot/"):
                raw = b'{"puuid":"secret-id"}'
            elif "by-puuid" in self.path:
                raw = b'["KR_1"]'
            else:
                raw = b'{"info":{"queueId":420}}'
            self.send_response(200)
            self.send_header("Content-Length",str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    with ThreadingHTTPServer(("127.0.0.1",0),Mock) as server:
        thread = Thread(target=server.serve_forever)
        thread.start()
        try:
            monkeypatch.setenv("RIFT_RIOT_API_KEY",key)
            client = RiotMatchV5Client(base_url=f"http://127.0.0.1:{server.server_port}", sleeper=delays.append)
            assert key not in repr(client)
            assert client.resolve_account_puuid("Red One","KR","asia") == "secret-id"
            assert delays == [2] and requests[0][0] == "/riot/account/v1/accounts/by-riot-id/Red%20One/KR"
            assert client.list_match_ids("secret-id",count=3) == ["KR_1"]
            assert requests[-1][0] == "/lol/match/v5/matches/by-puuid/secret-id/ids?queue=420&count=3"
            assert client.fetch_match("KR_1")["info"]["queueId"] == 420
            with pytest.raises(RiotRateLimitError) as exc:
                client.fetch_match("blocked")
            assert exc.value.retry_after == 2 and delays == [2,2,2] and key not in str(exc.value)
            for mid in ("redirect","huge"):
                with pytest.raises(RuntimeError) as exc:
                    client.fetch_match(mid)
                assert key not in str(exc.value)
            assert all(path != "/second" and token == key for path,token in requests)
        finally:
            server.shutdown()
            thread.join()


def test_transport_rejections(monkeypatch):
    for bad in ("", " ", "test\r\n","bad\0","ø","test\x7f"):
        with pytest.raises(ValueError):
            RiotMatchV5Client(bad)
    for host in ("http://example.org","https://10.0.0.1","http://localhost@10.0.0.1","http://127.0.0.1/path"):
        with pytest.raises(ValueError):
            RiotMatchV5Client("test",base_url=host)
    for addr in ("10.0.0.1","127.0.0.1","169.254.169.254","224.0.0.1","::1","fd00::1"):
        monkeypatch.setattr(socket,"getaddrinfo",lambda *a,**kw: [(0,0,0,"",(addr,443))])
        monkeypatch.setattr(socket,"create_connection",lambda *a,**kw: pytest.fail("Unsafe address reached"))
        with pytest.raises(RuntimeError):
            RiotMatchV5Client("test").fetch_match("KR_1")


def test_riot_deadline_covers_dns(monkeypatch):
    from threading import Event

    entered, release, finished = Event(), Event(), Event()

    def stalled(*args, **kwargs):
        entered.set()
        release.wait(2)
        finished.set()
        return []

    monkeypatch.setattr(socket, "getaddrinfo", stalled)
    try:
        with pytest.raises(RuntimeError):
            RiotMatchV5Client("fixture", timeout=.1).fetch_match("KR_2")
        assert entered.is_set() and not finished.is_set()
    finally:
        release.set()
