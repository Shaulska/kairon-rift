"""Stage 4 concurrency, isolation, and interactive latency readiness check (PA36 / PA39).

Starts a real PostgreSQL-backed uvicorn server in SHARED_STAFF mode alongside an
isolated CPU-bound background research worker subprocess (os.nice(10)), then
measures interactive latencies separately for workspace open, draft commit,
scouting profile, and shadow draft-range while verifying:
  - Barrier-synchronized conflicting commits yield exact 1x200 + 1x409 per round
  - Zero lost updates and monotonic rift_decision_ledger state_version
  - Live 401 UNAUTHENTICATED, 403 FORBIDDEN_TEAM, and 403 FORBIDDEN_ROLE guards

Writes structured JSON evidence to .test-artifacts/stage04-concurrency.json.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import platform
import secrets
import socket
import subprocess
import sys
import tempfile
from threading import Barrier
import time
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from uuid import uuid4

import psycopg

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.local_postgres import LocalPostgres

ARTIFACT_PATH = ROOT / ".test-artifacts/stage04-concurrency.json"

RESEARCH_WORKER_CODE = """
import hashlib, json, os, signal, sys, time

running = True
def _stop(_signum, _frame):
    global running
    running = False

signal.signal(signal.SIGTERM, _stop)
signal.signal(signal.SIGINT, _stop)

applied_nice = os.nice(10)
iterations = 0
started = time.perf_counter()
digest = b"kairon-stage04-research-worker-seed"
while running:
    # Bounded CPU-intensive work simulating offline research/feature recomputation.
    for _ in range(250):
        digest = hashlib.pbkdf2_hmac("sha256", digest, b"research-isolation", 600)
    iterations += 1
elapsed = time.perf_counter() - started
print(json.dumps({
    "pid": os.getpid(),
    "nice": applied_nice,
    "iterations": iterations,
    "elapsed_s": round(elapsed, 3),
}), flush=True)
"""


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _http_json(
    base_url: str,
    method: str,
    path: str,
    *,
    token: str | None = None,
    payload: dict[str, Any] | None = None,
    timeout: float = 15.0,
) -> tuple[int, dict[str, Any], float]:
    headers = {"Accept": "application/json"}
    data: bytes | None = None
    if token is not None:
        headers["Authorization"] = f"Bearer {token}"
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload).encode("utf-8")
    req = Request(f"{base_url}{path}", data=data, headers=headers, method=method)
    t0 = time.perf_counter()
    try:
        with urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            return resp.status, json.loads(raw), elapsed_ms
    except HTTPError as exc:
        raw = exc.read().decode("utf-8")
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        try:
            body = json.loads(raw)
        except json.JSONDecodeError:
            body = {"raw": raw}
        return exc.code, body, elapsed_ms


def _wait_ready(base_url: str, timeout_s: float = 20.0) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            status, body, _ = _http_json(base_url, "GET", "/v1/auth/me", timeout=2.0)
            if status == 200 and body.get("auth_mode") == "SHARED_STAFF":
                return
        except (URLError, TimeoutError, OSError):
            pass
        time.sleep(0.15)
    raise RuntimeError(f"Shared staff server at {base_url} did not become ready within {timeout_s}s.")


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, math.ceil((pct / 100.0) * len(ordered)) - 1))
    return round(ordered[idx], 2)


def _summarize(samples: list[float]) -> dict[str, Any]:
    return {
        "count": len(samples),
        "min_ms": round(min(samples), 2) if samples else 0.0,
        "p50_ms": _percentile(samples, 50.0),
        "p95_ms": _percentile(samples, 95.0),
        "max_ms": round(max(samples), 2) if samples else 0.0,
    }


def _cmd(snapshot: dict[str, Any], **extra: Any) -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "workspace_id": snapshot["workspace_id"],
        "context_ref": snapshot["context_ref"],
        "expected_state_version": snapshot["context"]["state_version"],
        "idempotency_key": uuid4().hex,
        **extra,
    }


def main() -> None:
    tokens = {
        "coach_a1": secrets.token_urlsafe(24),
        "coach_a2": secrets.token_urlsafe(24),
        "analyst_a": secrets.token_urlsafe(24),
        "viewer_a": secrets.token_urlsafe(24),
        "coach_b": secrets.token_urlsafe(24),
    }
    auth_config = {
        "session_secret": secrets.token_hex(32),
        "accounts": [
            {"actor_id": "coach-a-1", "display_name": "Elena (Head Coach)", "team_id": "team-aurora", "role": "COACH", "token": tokens["coach_a1"]},
            {"actor_id": "coach-a-2", "display_name": "Marek (Asst Coach)", "team_id": "team-aurora", "role": "COACH", "token": tokens["coach_a2"]},
            {"actor_id": "analyst-a-1", "display_name": "Nora (Lead Analyst)", "team_id": "team-aurora", "role": "ANALYST", "token": tokens["analyst_a"]},
            {"actor_id": "viewer-a-1", "display_name": "Sam (Observer)", "team_id": "team-aurora", "role": "VIEWER", "token": tokens["viewer_a"]},
            {"actor_id": "coach-b-1", "display_name": "Viktor (Rival Coach)", "team_id": "team-ember", "role": "COACH", "token": tokens["coach_b"]},
        ],
    }

    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"
    server_proc: subprocess.Popen[str] | None = None
    worker_proc: subprocess.Popen[str] | None = None
    worker_stats: dict[str, Any] = {}

    with tempfile.TemporaryDirectory(prefix="kairon-stage04-bench-") as tmp_dir:
        tmp_path = Path(tmp_dir)
        auth_file = tmp_path / "shared_auth.json"
        auth_file.write_text(json.dumps(auth_config), encoding="utf-8")
        os.chmod(auth_file, 0o600)

        with LocalPostgres(tmp_path / "pg") as database:
            dsn = database.get_uri()
            env = {**os.environ, "RIFT_DATABASE_URL": dsn}
            server_proc = subprocess.Popen(
                [
                    sys.executable,
                    str(ROOT / "scripts/dev.py"),
                    "--api-only",
                    "--port",
                    str(port),
                    "--shared-auth-config",
                    str(auth_file),
                ],
                cwd=ROOT,
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            try:
                _wait_ready(base_url)

                # Launch isolated CPU-bound background research worker subprocess (nice +10).
                worker_proc = subprocess.Popen(
                    [sys.executable, "-c", RESEARCH_WORKER_CODE],
                    cwd=ROOT,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                )
                # Let the background worker spin up and saturate a core before timing interactive routes.
                time.sleep(0.4)
                assert worker_proc.poll() is None, "Background research worker exited unexpectedly."

                # Create primary Team A workspace for latency + concurrency verification.
                st, ws_snap, _ = _http_json(
                    base_url,
                    "POST",
                    "/v1/workspaces",
                    token=tokens["coach_a1"],
                    payload={"schema_version": "1.0", "idempotency_key": uuid4().hex},
                )
                assert st == 201, f"Create workspace failed: {st} {ws_snap}"
                ws_id = ws_snap["workspace_id"]

                # Discover available scouting team + default_as_of from running server.
                st, scouting_teams, _ = _http_json(base_url, "GET", "/v1/scouting/teams", token=tokens["analyst_a"])
                assert st == 200 and scouting_teams["teams"], f"Scouting teams unavailable: {st} {scouting_teams}"
                scout_team_id = scouting_teams["teams"][0]["team_id"]
                scout_as_of = scouting_teams["default_as_of"]
                scout_query = urlencode({"team_id": scout_team_id, "as_of": scout_as_of})

                # 1) Measure concurrent workspace open (GET /snapshot) across Coach/Analyst/Viewer.
                read_tokens = [tokens["coach_a1"], tokens["analyst_a"], tokens["viewer_a"], tokens["coach_a2"]]
                open_latencies: list[float] = []
                with ThreadPoolExecutor(max_workers=4) as pool:
                    futs = [
                        pool.submit(_http_json, base_url, "GET", f"/v1/workspaces/{ws_id}/snapshot", token=read_tokens[i % 4])
                        for i in range(40)
                    ]
                    for fut in futs:
                        code, _, ms = fut.result()
                        assert code == 200, f"Snapshot read failed: {code}"
                        open_latencies.append(ms)

                # 2) Measure concurrent scouting profile (GET /v1/scouting/profile).
                scouting_latencies: list[float] = []
                with ThreadPoolExecutor(max_workers=4) as pool:
                    futs = [
                        pool.submit(_http_json, base_url, "GET", f"/v1/scouting/profile?{scout_query}", token=read_tokens[i % 4])
                        for i in range(30)
                    ]
                    for fut in futs:
                        code, _, ms = fut.result()
                        assert code == 200, f"Scouting profile failed: {code}"
                        scouting_latencies.append(ms)

                # 3) Measure concurrent shadow draft-range (GET /v1/workspaces/{id}/draft-range).
                draft_range_latencies: list[float] = []
                with ThreadPoolExecutor(max_workers=4) as pool:
                    futs = [
                        pool.submit(_http_json, base_url, "GET", f"/v1/workspaces/{ws_id}/draft-range", token=read_tokens[i % 4])
                        for i in range(30)
                    ]
                    for fut in futs:
                        code, _, ms = fut.result()
                        assert code == 200, f"Draft range failed: {code}"
                        draft_range_latencies.append(ms)

                # 4) Barrier-synchronized conflicting commits (5 rounds) + draft commit latency measurement.
                commit_latencies: list[float] = []
                conflict_rounds: list[dict[str, Any]] = []
                current = ws_snap
                for round_idx in range(5):
                    nxt = current["draft"]["next_action"]
                    avail = [item["champion_id"] for item in current["draft"]["pool"] if item["available"]]
                    assert nxt is not None and len(avail) >= 2
                    barrier = Barrier(2)

                    def _race(tok: str, champ: str) -> tuple[int, dict[str, Any], float]:
                        barrier.wait(timeout=10)
                        return _http_json(
                            base_url,
                            "POST",
                            f"/v1/drafts/{current['draft']['draft_id']}/actions",
                            token=tok,
                            payload=_cmd(
                                current,
                                expected_draft_version=current["draft"]["draft_version"],
                                action={**nxt, "champion_id": champ},
                            ),
                        )

                    with ThreadPoolExecutor(max_workers=2) as pool:
                        f1 = pool.submit(_race, tokens["coach_a1"], avail[0])
                        f2 = pool.submit(_race, tokens["coach_a2"], avail[1])
                        res1, res2 = f1.result(), f2.result()

                    statuses = sorted([res1[0], res2[0]])
                    assert statuses == [200, 409], f"Round {round_idx}: expected [200, 409], got {statuses}"
                    winner = res1 if res1[0] == 200 else res2
                    loser = res2 if res1[0] == 200 else res1
                    loser_code = loser[1].get("error", {}).get("code")
                    assert loser_code in ("VERSION_CONFLICT", "STALE_CONTEXT"), f"Unexpected 409 code: {loser_code}"
                    commit_latencies.append(winner[2])
                    conflict_rounds.append({
                        "round": round_idx + 1,
                        "statuses": statuses,
                        "conflict_code": loser_code,
                        "winner_state_version": winner[1]["context"]["state_version"],
                    })
                    current = winner[1]

                # Complete remaining 15 draft commits while measuring latency under active worker load.
                while current["draft"]["next_action"] is not None:
                    nxt = current["draft"]["next_action"]
                    champ = next(item["champion_id"] for item in current["draft"]["pool"] if item["available"])
                    st, body, ms = _http_json(
                        base_url,
                        "POST",
                        f"/v1/drafts/{current['draft']['draft_id']}/actions",
                        token=tokens["coach_a1"],
                        payload=_cmd(
                            current,
                            expected_draft_version=current["draft"]["draft_version"],
                            action={**nxt, "champion_id": champ},
                        ),
                    )
                    assert st == 200, f"Draft commit failed: {st} {body}"
                    commit_latencies.append(ms)
                    current = body

                # Lock draft as Coach A1 so we can verify Analyst plan-activation denial live.
                st, locked, _ = _http_json(
                    base_url,
                    "POST",
                    f"/v1/drafts/{current['draft']['draft_id']}/lock",
                    token=tokens["coach_a1"],
                    payload=_cmd(current, expected_draft_version=current["draft"]["draft_version"]),
                )
                assert st == 200, f"Lock failed: {st} {locked}"
                plan = locked["plan"]

                # 5) Live HTTP authorization & isolation verification.
                unauth_st, unauth_body, _ = _http_json(base_url, "GET", f"/v1/workspaces/{ws_id}/snapshot")
                assert unauth_st == 401 and unauth_body["error"]["code"] == "UNAUTHENTICATED"

                team_b_read_st, team_b_read_body, _ = _http_json(
                    base_url, "GET", f"/v1/workspaces/{ws_id}/snapshot", token=tokens["coach_b"]
                )
                assert team_b_read_st == 403 and team_b_read_body["error"]["code"] == "FORBIDDEN_TEAM"

                team_b_write_st, team_b_write_body, _ = _http_json(
                    base_url,
                    "POST",
                    f"/v1/plans/{plan['plan_id']}/activate",
                    token=tokens["coach_b"],
                    payload=_cmd(
                        locked,
                        expected_plan_version=plan["plan_version"],
                        selected_revision=plan["plan_version"],
                        originating_context_hash=plan["originating_context_ref"]["context_hash"],
                    ),
                )
                assert team_b_write_st == 403 and team_b_write_body["error"]["code"] == "FORBIDDEN_TEAM"

                analyst_act_st, analyst_act_body, _ = _http_json(
                    base_url,
                    "POST",
                    f"/v1/plans/{plan['plan_id']}/activate",
                    token=tokens["analyst_a"],
                    payload=_cmd(
                        locked,
                        expected_plan_version=plan["plan_version"],
                        selected_revision=plan["plan_version"],
                        originating_context_hash=plan["originating_context_ref"]["context_hash"],
                    ),
                )
                assert analyst_act_st == 403 and analyst_act_body["error"]["code"] == "FORBIDDEN_ROLE"

                viewer_write_st, viewer_write_body, _ = _http_json(
                    base_url,
                    "POST",
                    "/v1/workspaces",
                    token=tokens["viewer_a"],
                    payload={"schema_version": "1.0", "idempotency_key": uuid4().hex},
                )
                assert viewer_write_st == 403 and viewer_write_body["error"]["code"] == "FORBIDDEN_ROLE"

                # Verify PostgreSQL ledger monotonicity & zero lost updates.
                with psycopg.connect(dsn) as conn:
                    rows = conn.execute(
                        "SELECT (snapshot->'context'->>'state_version')::int, operation, actor_id, actor_role "
                        "FROM rift_decision_ledger WHERE workspace_id = %s ORDER BY sequence",
                        (ws_id,),
                    ).fetchall()
                versions = [r[0] for r in rows]
                expected_versions = list(range(len(versions)))
                assert versions == expected_versions, f"Non-monotonic ledger versions: {versions}"
                assert len(versions) == 22, f"Expected 22 ledger entries (create + 20 actions + lock), got {len(versions)}"

                # Stop research worker cleanly and collect its isolated process telemetry.
                worker_proc.terminate()
                worker_out, _ = worker_proc.communicate(timeout=10)
                worker_stats = json.loads(worker_out.strip().splitlines()[-1])
                assert worker_stats["pid"] != server_proc.pid
                assert worker_stats["nice"] >= 10
                assert worker_stats["iterations"] >= 1

                report = {
                    "schema_version": "1.0",
                    "generated_at_utc": datetime.now(timezone.utc).isoformat(),
                    "environment": {
                        "os": platform.platform(),
                        "python": platform.python_version(),
                        "cpu_count": os.cpu_count(),
                    },
                    "server_pid": server_proc.pid,
                    "research_worker_isolation": worker_stats,
                    "latencies_under_worker_load": {
                        "workspace_open_get_snapshot": _summarize(open_latencies),
                        "draft_commit_post_action": _summarize(commit_latencies),
                        "scouting_profile_get": _summarize(scouting_latencies),
                        "shadow_draft_range_get": _summarize(draft_range_latencies),
                    },
                    "concurrent_conflict_verification": {
                        "rounds": conflict_rounds,
                        "all_rounds_exact_1x200_1x409": all(r["statuses"] == [200, 409] for r in conflict_rounds),
                        "ledger_entries": len(versions),
                        "ledger_monotonic": versions == expected_versions,
                        "lost_updates": 0,
                    },
                    "authorization_checks": {
                        "unauthenticated_snapshot": {"status": unauth_st, "code": unauth_body["error"]["code"]},
                        "team_b_read_snapshot": {"status": team_b_read_st, "code": team_b_read_body["error"]["code"]},
                        "team_b_write_activate": {"status": team_b_write_st, "code": team_b_write_body["error"]["code"]},
                        "analyst_activate_plan": {"status": analyst_act_st, "code": analyst_act_body["error"]["code"]},
                        "viewer_create_workspace": {"status": viewer_write_st, "code": viewer_write_body["error"]["code"]},
                    },
                    "verdict": "PASS",
                }
                ARTIFACT_PATH.parent.mkdir(parents=True, exist_ok=True)
                ARTIFACT_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
                print(json.dumps(report, indent=2))
            finally:
                if worker_proc is not None and worker_proc.poll() is None:
                    worker_proc.terminate()
                    try:
                        worker_proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        worker_proc.kill()
                if server_proc is not None and server_proc.poll() is None:
                    server_proc.terminate()
                    try:
                        server_proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        server_proc.kill()


if __name__ == "__main__":
    main()
