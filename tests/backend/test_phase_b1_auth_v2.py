"""Real PostgreSQL and a loopback-only signing provider. No provider credentials."""
import base64
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import secrets
from threading import Thread
import time
from urllib.parse import parse_qs, urlsplit

from fastapi.testclient import TestClient
import pytest

from rift_oracle import accounts_auth as accounts
from rift_oracle.app import create_app
from rift_oracle.auth import SESSION_COOKIE_NAME

AUTH = "/v1/auth/"
GOOGLE = AUTH + "oidc/google/"
LOGIN = {"email": "user@example.org", "password": "long enough for testing"}


def test_modes(postgres, monkeypatch):
    url = postgres.get_uri()
    with TestClient(create_app(url)) as client:
        assert client.get(AUTH + "me").json()["auth_mode"] == "LOCAL_LOOPBACK"
        assert client.get("/v1/demo/fixture").is_success
    token = secrets.token_urlsafe(24)
    staff = {"accounts": [{"actor_id": "staff", "team_id": "a", "display_name": "Staff",
                           "role": "COACH", "token": token}]}
    with TestClient(create_app(url, staff_auth=staff)) as client:
        assert client.post(AUTH + "session", json={"token": token}).json()["auth_mode"] == "SHARED_STAFF"
        assert client.get("/v1/demo/fixture").is_success
    monkeypatch.setenv(accounts.ACCOUNTS_ENV, '{"allow_email_registration":false}')
    with pytest.raises(ValueError, match="cannot both"):
        create_app(url, staff_auth=staff)
    with TestClient(create_app(url)) as client:
        assert client.get("/v1/demo/fixture").status_code == 401
        assert client.post(AUTH + "register", json=LOGIN).status_code == 403
        assert client.get(GOOGLE + "start").status_code == 403
        assert client.get(AUTH + "me", headers={"origin": "https://bad.example"}).status_code == 403


def test_password_session(postgres, monkeypatch):
    app = create_app(postgres.get_uri(), accounts_auth={})
    with TestClient(app, base_url="https://testserver") as client:
        for bad in ({"password": "x"*129}, {"password": "x"*11}, {"email": "bad\r@example.org"},
                    {"email": "bad"}, {"email": "a"*255+"@example.org"}):
            response = client.post(AUTH+"register", json=LOGIN | bad)
            assert response.status_code == 422 and LOGIN["password"] not in response.text
        response = client.post(AUTH+"register", json=LOGIN | {"email": " User@Example.ORG "})
        assert response.status_code == 201 and response.json()["email"] == LOGIN["email"]
        assert response.headers["cache-control"] == "no-store"
        assert all(flag in response.headers["set-cookie"] for flag in ("HttpOnly", "Secure", "SameSite=lax"))
        assert "password" not in response.text
        with app.state.store.connect() as db:
            stored, verified = db.execute("SELECT password_hash,email_verified FROM rift_users WHERE email=%s",
                                          (LOGIN["email"],)).fetchone()
        assert client.post(AUTH+"login", json=LOGIN | {"password": "wrong enough password"}).status_code == 401
        assert stored.startswith("scrypt$16384$8$1$") and not verified
        assert stored != accounts.hash_password(LOGIN["password"])
        assert accounts.verify_password(LOGIN["password"], stored)
        assert client.post(AUTH+"register", json=LOGIN).status_code == 409
        assert client.post(AUTH+"logout", json={}).is_success
        assert client.get("/v1/demo/fixture").status_code == 401
        assert client.post(AUTH+"login", json=LOGIN).is_success
        with app.state.store.connect() as db:
            db.execute("UPDATE rift_users SET password_hash=%s WHERE email=%s",
                       (accounts.hash_password(LOGIN["password"]), LOGIN["email"]))
        assert not client.get(AUTH+"me").json()["authenticated"]
        assert client.post(AUTH+"login", json=LOGIN).is_success
        with app.state.store.connect() as db:
            db.execute("UPDATE rift_users SET status='DISABLED' WHERE email=%s", (LOGIN["email"],))
        assert client.get("/v1/demo/fixture").status_code == 401
        assert client.post(AUTH+"login", json=LOGIN).status_code == 401
        calls = []
        derive = accounts.hashlib.scrypt

        def counted(*args, **kwargs):
            calls.append(kwargs["n"])
            return derive(*args, **kwargs)

        monkeypatch.setattr(accounts.hashlib, "scrypt", counted)
        unknown = LOGIN | {"email": "missing@example.org"}
        for _ in range(10):
            assert client.post(AUTH+"login", json=unknown).status_code == 401
        assert calls == [16384]*10
        for path in ("login", "register"):
            limited = client.post(AUTH+path, json=unknown | {"email": " Missing@example.org "})
            assert limited.status_code == 429 and limited.headers["retry-after"] == "60"


# Public test-only RSA factors. Never used by application code.
P = int(
    "0xdb1eed2f43019431d3bcf7c040a514a438c95ba2868f06134db533a39f074334822649fdaaf4120ec41e"
    "203c1f5f0346b406f5c7660e4eb1aabe0f8990a78fcab9cce1539a6bb39354e40c3c4261ef3aef07800668"
    "e8b6ecbb4bc00e4412745b77bf2f20f0518998db992492c02ae59aaa2cacda7a38f2eca54615e72232f277", 16)
Q = int(
    "0xd9ad218585dc67b29dc9958b03543b6caf191d48355c7de806c02db0434bd7d7faaca72167963df17b3a"
    "918ce274d2bd314aa0fa500c7295630490ce3a6584e2c10724035a3d41fc28b97fe6e1646d8e6a49280a10"
    "56bede098a8c28d8c18a421c650f30c6fc63ba22dd0404bd44a7ff52589d2e571b1fc031dadaa0f4590359", 16)
D = pow(65537, -1, (P-1)*(Q-1))


def b64(value):
    return base64.urlsafe_b64encode(value).decode().rstrip("=")


def jwt(header, claims, tamper):
    signing = ".".join(b64(json.dumps(v).encode()) for v in (header, claims)).encode()
    digest = bytes.fromhex("3031300d060960864801650304020105000420") + hashlib.sha256(signing).digest()
    block = b"\x00\x01" + b"\xff"*202 + b"\x00" + digest
    signature = pow(int.from_bytes(block, "big"), D, P*Q) ^ int(tamper)
    return signing.decode() + "." + b64(signature.to_bytes(256, "big"))


class IdP(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, body, code=200):
        self.send_response(code)
        self.end_headers()
        self.wfile.write(json.dumps(body).encode())

    def do_GET(self):
        self.server.fetches += 1
        self.reply({"keys": [{"kid": self.server.kid, "kty": "RSA", "use": "sig", "e": "AQAB",
                              "n": b64((P*Q).to_bytes(256, "big"))}]})

    def do_POST(self):
        data = parse_qs(self.rfile.read(int(self.headers["Content-Length"])).decode())
        server = self.server
        challenge = b64(hashlib.sha256(data["code_verifier"][0].encode()).digest())
        if (challenge != server.challenge or data["client_id"] != ["client"] or data["client_secret"] != ["test"]
                or data["redirect_uri"] != [server.url+"/callback"] or data["grant_type"] != ["authorization_code"]
                or self.headers.get_content_type() != "application/x-www-form-urlencoded"):
            return self.reply({}, 400)
        case = data["code"][0]
        if case == "redirect":
            self.send_response(302)
            self.send_header("Location", server.url+"/keys")
            self.end_headers()
            return
        if case == "large":
            return self.reply({"id_token": "x"*65537})
        now = int(time.time())
        claims = {"iss": server.url, "aud": "client", "nonce": server.nonce, "exp": now+600,
                  "iat": now, "email": "oidc@example.org", "email_verified": True, "sub": "google-1"}
        claims.update({"expired": {"exp": now-61}, "future": {"iat": now+301}, "unverified": {"email_verified": False},
                       "string": {"email_verified": "true"}, "azp": {"aud": ["client", "two"]},
                       "multi": {"aud": ["client", "two"], "azp": "client"},
                       "collision": {"sub": "google-2", "email": "collision@example.org"},
                       "link": {"sub": "google-3", "email": "link@example.org"}}.get(case, {}))
        if case in ("iss", "aud", "nonce"):
            claims[case] = "wrong"
        header = {"alg": case if case in ("none", "RS384", "HS256") else "RS256",
                  "kid": "missing" if case == "kid" else server.kid}
        self.reply({"id_token": jwt(header, claims, case == "tamper")})


@pytest.fixture
def provider():
    with ThreadingHTTPServer(("127.0.0.1", 0), IdP) as server:
        server.url = "http://127.0.0.1:" + str(server.server_port)
        server.kid, server.fetches = "first", 0
        thread = Thread(target=server.serve_forever)
        thread.start()
        try:
            yield server
        finally:
            server.shutdown()
            thread.join()


def test_oidc(postgres, provider):
    url = provider.url
    cfg = dict(client_id="client", client_secret="test", authorization_endpoint=url+"/auth", issuer=url,
               token_endpoint=url+"/token", jwks_uri=url+"/keys", redirect_uri=url+"/callback")
    app = create_app(postgres.get_uri(), accounts_auth={"google_oidc": cfg, "bootstrap_users": [
        {"email": "link@example.org", "user_id": "linked", "email_verified": True},
    ]})
    with TestClient(app, follow_redirects=False) as client:
        assert client.post(AUTH+"register", json=LOGIN | {"email": "collision@example.org"}).is_success
        for path in ("https://example.org", "//other", "/\\other", "/%2fother", "/a\nb", "/https:evil"):
            assert client.get(GOOGLE+"start", params={"return_to": path}).status_code == 422

        def begin():
            result = client.get(GOOGLE+"start", params={"return_to": "/?workspace=test"}).json()
            params = parse_qs(urlsplit(result["authorization_url"]).query)
            assert params["code_challenge_method"] == ["S256"] and params["state"] == [result["state"]]
            provider.challenge = params["code_challenge"][0]
            provider.nonce = params["nonce"][0]
            return result["state"]

        def callback(state, case):
            return client.get(GOOGLE+"callback", params={"state": state, "code": case})

        state = begin()
        with TestClient(create_app(postgres.get_uri(), accounts_auth={"google_oidc": cfg})) as other:
            assert other.get(GOOGLE+"callback", params={"state": state, "code": "valid"}).status_code == 401
        response = callback(state, "valid")
        assert response.status_code == 303 and response.headers["location"] == "/?workspace=test"
        assert SESSION_COOKIE_NAME in response.headers["set-cookie"]
        assert client.get(AUTH+"me").json()["email"] == "oidc@example.org"
        assert callback(state, "valid").status_code == 401
        assert provider.fetches == 1
        assert client.get(GOOGLE+"start?redirect=true").status_code == 302
        for case in ("none", "HS256", "RS384", "tamper", "iss", "aud", "nonce", "expired", "future",
                     "unverified", "string", "collision", "azp", "large", "redirect", "kid", "pkce", "stale"):
            state = begin()
            if case == "pkce":
                provider.challenge = "different"
            if case == "stale":
                with app.state.store.connect() as db:
                    db.execute("UPDATE rift_auth_oidc_states SET expires_at_utc=NOW() WHERE state=%s", (state,))
            assert callback(state, case).status_code == 401, case
            assert callback(state, "valid").status_code == 401
        assert provider.fetches == 2
        provider.kid = "rotated"
        assert callback(begin(), "multi").status_code == 303 and provider.fetches == 3
        assert callback(begin(), "link").status_code == 303
        assert client.get(AUTH+"me").json()["user_id"] == "linked"


def test_transport(monkeypatch):
    for url in ("http://remote.example", "https://10.0.0.2", "https://169.254.169.254", "https://[fc00::1]",
                "https://evil@localhost", "file:///test"):
        with pytest.raises(ValueError):
            accounts._endpoint(url)
    monkeypatch.setattr(accounts.socket, "getaddrinfo", lambda *a, **kw: [(0, 0, 0, "", ("192.168.1.2", 443))])
    with pytest.raises(ValueError, match="Unsafe"):
        accounts._request("https://remote.example", time.monotonic()+1)
