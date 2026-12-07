# Kairon Rift Operator Setup, Operations & Recovery Guide

**Baseline:** Stage 7 (`WF-097`) · **Application:** `0.1.0` · **Audience:** Clean-host operators, team engineers, and offline competition judges.

This guide documents how to provision, start, verify, back up, rotate secrets for, and recover Kairon Rift on a clean persistent host without manual data uploads or committed secrets. A separate **Offline Judge Quick Start** is included at the bottom for credential-free synthetic evaluation.

> **Honest Deployment & Entitlement Disclosure**
> - `24H_UNATTENDED_SOAK_RUN`: **`PENDING_DEPLOYMENT`** (Stage 7 verifies controlled fault/restart recovery via `scripts/check_stage07_ops_recovery.py`, not a 24-hour live production soak).
> - GRID File Download API entitlement: **`HTTP_403_UNPROVISIONED`** on the current Open Access credential (Central Data + delayed Series State/Loopfeed are supported where provisioned; historical archive downloads require separate GRID entitlement).
> - Model serving admission: **`MODEL_NOT_ADMITTED`**, **`M08_MODEL_NOT_ADMITTED`**, and **`SCRIM_FEED_NOT_PROVISIONED`** remain enforced until independent `G0–G8` gates and authorized feeds are satisfied.
> - Human professional coach evaluation (`H06`): **`NOT_RUN`** (see [H06 Evaluation Protocol](H06_EVALUATION_PROTOCOL.md)).

---

## 1. Runtime & Storage Prerequisites

| Component | Requirement | Notes |
|---|---|---|
| Operating System | macOS, Linux, or Windows (64-bit) | Verified on macOS arm64; cross-OS browser matrix tracked separately. |
| Python | 3.12 (`uv` recommended) | Zero new runtime dependencies outside `pyproject.toml` / `uv.lock`. |
| Node.js / npm | Node 20+ with `npm` | Required to verify contracts (`contracts/`) and build the React client (`frontend/`). |
| PostgreSQL | Local managed instance via [scripts/local_postgres.py](../scripts/local_postgres.py) (`pgserver`), or external `RIFT_DATABASE_URL` | Shared production deployments should supply a dedicated managed PostgreSQL instance via `RIFT_DATABASE_URL`. |
| Local Disk | >= 500 MB free (synthetic/ops), >= 2 GB if caching Data Dragon portraits & local scouting SQLite | Keep persistent `--data-dir` and `--ops-state-dir` on `0o700` operator-owned paths outside Git. |

---

## 2. Clean-Host Toolchain Setup

Run from the repository root:

```bash
uv sync --frozen
npm ci --prefix contracts --ignore-scripts
npm ci --prefix frontend
npm run build --prefix frontend
```

Verify contract parity before starting services:

```bash
uv run python scripts/generate_contracts.py --check
npm run check --prefix contracts
```

> **Shell Note:** If `uv` is installed in a local toolchain rather than your default `$PATH`, activate it first (`source .local/activate-toolchain` when present) or substitute `.venv/bin/python` wherever this guide writes `uv run python`.

---

## 3. Clean-Host Start Commands (Isolated Ports & Storage)

Always pass explicit `--data-dir`, `--ops-state-dir`, and `--port` flags when running multiple instances on the same host so PostgreSQL locks (`runner.lock`) and ops SQLite files (`ops_state.sqlite`) never collide.

### 3.1 Single-User Local Loopback Mode (Default)

```bash
uv run python scripts/dev.py \
  --port 8000 \
  --data-dir .local/pg-primary \
  --ops-state-dir .local/ops-primary
```

Confirm server health, read-only ops status, and headless workspace creation:

```bash
curl -sS http://127.0.0.1:8000/health
curl -i -sS http://127.0.0.1:8000/v1/ops/health
curl -sS -X POST http://127.0.0.1:8000/v1/workspaces \
  -H "Content-Type: application/json" \
  -d '{"schema_version":"1.0","idempotency_key":"operator-smoke-001"}'
```

Stop the server cleanly with `Ctrl-C` (`SIGINT`) so `LocalPostgres` shuts down its managed PostgreSQL child cleanly. If `dev.py` was killed abruptly (`SIGKILL`), check for any lingering `postgres` process pointing at your `--data-dir` and stop it with `kill -TERM <pid>` before reusing that `--data-dir`.

### 3.2 Opt-In Shared Staff Mode (`SHARED_STAFF`)

Non-loopback `--host` bindings require `--shared-auth-config` (or `RIFT_SHARED_AUTH_JSON`) plus explicit `RIFT_ALLOWED_HOSTS` and `RIFT_ALLOWED_ORIGINS` (wildcards `*` are rejected). Never commit auth configs or plaintext tokens to Git.

Generate a local `0o600` shared auth config (example structure with SHA-256 token hashes):

```json
{
  "session_secret": "replace-with-64-hex-char-random-secret-generated-locally-00000000",
  "accounts": [
    {
      "actor_id": "coach-team-a",
      "display_name": "Head Coach",
      "team_id": "team-aurora",
      "role": "COACH",
      "token_sha256": "0000000000000000000000000000000000000000000000000000000000000000"
    },
    {
      "actor_id": "analyst-team-a",
      "display_name": "Lead Analyst",
      "team_id": "team-aurora",
      "role": "ANALYST",
      "token_sha256": "1111111111111111111111111111111111111111111111111111111111111111"
    }
  ]
}
```

Start the shared server:

```bash
export RIFT_ALLOWED_HOSTS="127.0.0.1,localhost,kairon.internal.example"
export RIFT_ALLOWED_ORIGINS="https://kairon.internal.example"

uv run python scripts/dev.py \
  --host 0.0.0.0 \
  --port 8443 \
  --data-dir /var/lib/kairon-rift/pg \
  --ops-state-dir /var/lib/kairon-rift/ops \
  --shared-auth-config /etc/kairon-rift/staff_auth.json
```

Verify authenticated access (unauthenticated requests return `401 UNAUTHENTICATED` with `Cache-Control: no-store`):

```bash
curl -i -sS http://127.0.0.1:8443/v1/ops/health
curl -sS -H "Authorization: Bearer $KAIRON_STAFF_TOKEN" http://127.0.0.1:8443/v1/ops/health
```

---

## 4. External Source Provisioning & Scope

### 4.1 One-Time GRID Open Access Credential Provisioning

- Provision `RIFT_GRID_OPEN_ACCESS_KEY` exclusively via your OS secret store (e.g. macOS Keychain `security find-generic-password`) or a restricted `0o600` service environment file outside the repository.
- **Never** pass API keys on the command line, in shell history, in prompts, in logs, in screenshots, in browser storage, or in Git commits.
- Verify entitlement on the public LoL Loopfeed (`series_id = "3"`) first before pointing at any permitted tournament series:

```bash
export RIFT_GRID_OPEN_ACCESS_KEY="$(security find-generic-password -a "$USER" -s "kairon-rift-grid-open-access" -w)"
uv run python scripts/dev.py --grid-series-id 3 --ops-state-dir .local/ops-primary
```

- Each real tournament series requires its own verified catalog identity, entitlement, and competition patch assignment. See [GRID Source Admission](GRID_SOURCE_ADMISSION.md).

### 4.2 Riot Data Dragon Public Static Sources (No API Key Required)

Riot Data Dragon public static endpoints are fetched exclusively by [backend/rift_oracle/adapters/riot_static.py](../backend/rift_oracle/adapters/riot_static.py):

- Version index: `https://ddragon.leagueoflegends.com/api/versions.json`
- Versioned champion summary: `https://ddragon.leagueoflegends.com/cdn/<build>/data/en_US/champion.json`
- Versioned square portraits: `https://ddragon.leagueoflegends.com/cdn/<build>/img/champion/<filename>.png`

Refresh the pinned local catalog into `.local/data-dragon/catalog.sqlite3`:

```bash
uv run python scripts/refresh_riot_catalog.py
```

Historical patch analysis must pin the exact verified historical patch (`--patch 16.22`) and never substitute the latest public Data Dragon build as proof of tournament legality.

---

## 5. Polling, Backfill & Operational Health Monitoring

The persistent ops runner (`scripts/ops_daemon.py`) maintains idempotent cursors, payload SHA-256 digests, quarantine records, patch bindings, model registry states, and alerts inside `<ops-state-dir>/ops_state.sqlite` (`0o600` permissions).

### 5.1 Run a Single Backfill / Intake Cycle

```bash
uv run python scripts/ops_daemon.py \
  --state-dir .local/ops-primary \
  --mode synthetic \
  --once
```

For a configured host with provisioned `RIFT_GRID_OPEN_ACCESS_KEY` and local Riot catalog:

```bash
uv run python scripts/ops_daemon.py \
  --state-dir /var/lib/kairon-rift/ops \
  --mode configured \
  --poll-interval-seconds 60
```

### 5.2 Verify First Ingest & Inspect Health

Via CLI (exits `0` if `HEALTHY`/`UNCONFIGURED`, `1` if `DEGRADED`):

```bash
uv run python scripts/ops_daemon.py --state-dir .local/ops-primary --check-health
```

Via HTTP (`GET /v1/ops/health`, `Cache-Control: no-store`, enforces `workspace.read` in `SHARED_STAFF` mode):

```bash
curl -sS http://127.0.0.1:8000/v1/ops/health
```

### 5.3 Interpreting Operational Alerts

| Alert Code | Meaning | Operator Action |
|---|---|---|
| `RATE_LIMITED_429` | Upstream returned HTTP 429; runner backed off and retried. | Increase `--poll-interval-seconds` if persistent; no manual backfill needed. |
| `AUTH_EXPIRED_401` | Upstream rejected credentials (`401`/`403`) or env key missing. Feed marked `AUTH_BLOCKED`. | Rotate/re-provision `RIFT_GRID_OPEN_ACCESS_KEY` (see §6) and restart daemon; cursor is preserved. |
| `NETWORK_DROP` | Transport socket/TLS drop during polling. | Runner retries automatically and resumes from persisted cursor once connectivity returns. |
| `STALE_STATE` | Feed exceeded freshness threshold without a successful sync. | Inspect network/auth alerts and run `ops_daemon.py --state-dir /var/lib/kairon-rift/ops --mode configured --once` to confirm catch-up. |
| `QUARANTINED_INPUT` | Partial, schema-invalid, or unauthorized payload quarantined. | Inspect `intake_records` metadata in `ops_state.sqlite`; original SHA-256 is preserved without polluting admitted data. |
| `UNKNOWN_TOURNAMENT_PATCH` | Competition patch missing or unverified for a series. | Keep binding pending until verified from official tournament evidence; never guess latest patch. |
| `LATE_DATA_DRAGON_RELEASE` | Tournament patch has no Data Dragon build at cutoff. | Re-run catalog refresh once Riot publishes the build; prior cutoffs remain intact. |
| `GATE_REJECTED` | Candidate model failed one or more `G0–G8` admission gates. | Inspect persisted `diagnostic_artifact_id`; serving stays on prior admitted version or `MODEL_NOT_ADMITTED`. |

---

## 6. Secret Rotation Procedure

### 6.1 Rotating `RIFT_GRID_OPEN_ACCESS_KEY`

1. Store the new key in your OS secret store / `0o600` service environment file.
2. Restart `scripts/ops_daemon.py` and `scripts/dev.py` (when `--grid-series-id` is active).
3. Run `uv run python scripts/ops_daemon.py --state-dir /var/lib/kairon-rift/ops --mode configured --once` and confirm `GET /v1/ops/health` shows the GRID feed returning to `HEALTHY` with no new `AUTH_EXPIRED_401` alerts.

### 6.2 Rotating `SHARED_STAFF` Staff Tokens & `session_secret`

1. Generate new >= 16-character random tokens and compute their SHA-256 hashes (`hashlib.sha256(token.encode()).hexdigest()`).
2. Update `token_sha256` entries and rotate `session_secret` (invalidates all existing `kairon_staff_session` cookies immediately) in your `0o600` auth JSON file.
3. Restart `scripts/dev.py`; staff sign back in via `POST /v1/auth/session`.

---

## 7. PostgreSQL Backup & Restore (Verified Procedure)

Run these commands from the repository root. This procedure is verified end-to-end against the PostgreSQL binaries shipped with `scripts/local_postgres.py` (`pgserver`). For an external PostgreSQL host, substitute your system `pg_dump` / `pg_restore` and `$RIFT_DATABASE_URL` (passing passwords via `PGPASSWORD` or `.pgpass`, never on the command line).

### 7.1 Backup (`pg_dump --format=custom`)

While the managed instance (or external PostgreSQL) is running, export a consistent custom-format archive (`umask 077` so the dump is created with `0o600` permissions from birth, password passed via `PGPASSWORD` environment variable rather than CLI args):

```bash
umask 077
uv run python - <<'PY'
import json
import os
import subprocess
from pathlib import Path
from scripts.local_postgres import LocalPostgres

os.umask(0o077)
pg_dump = LocalPostgres._binary("pg_dump")
cfg = json.loads(Path(".local/pg-primary/connection.json").read_text(encoding="utf-8"))
backup_file = Path(".local/kairon-backup.dump")
env = {**os.environ, "PGPASSWORD": cfg["password"]}
subprocess.run(
    [
        pg_dump,
        "--format=custom",
        "--host", "127.0.0.1",
        "--port", str(cfg["port"]),
        "--username", cfg["user"],
        "--file", str(backup_file),
        "postgres",
    ],
    env=env,
    check=True,
)
os.chmod(backup_file, 0o600)
print(f"Backup written to {backup_file} (0o600)")
PY
```

Also back up `<ops-state-dir>/ops_state.sqlite` using SQLite's online backup API with restricted permissions:

```bash
(umask 077 && sqlite3 .local/ops-primary/ops_state.sqlite ".backup '.local/ops-backup.sqlite'")
```

### 7.2 Restore (`pg_restore --clean --if-exists --no-owner`)

Restore into a clean target `--data-dir` (or fresh PostgreSQL database):

```bash
uv run python - <<'PY'
import os
import subprocess
from pathlib import Path
from urllib.parse import urlparse
from scripts.local_postgres import LocalPostgres

with LocalPostgres(Path(".local/pg-restored")) as db:
    parsed = urlparse(db.get_uri())
    pg_restore = LocalPostgres._binary("pg_restore")
    env = {**os.environ, "PGPASSWORD": parsed.password or ""}
    subprocess.run(
        [
            pg_restore,
            "--clean",
            "--if-exists",
            "--no-owner",
            "--host", parsed.hostname or "127.0.0.1",
            "--port", str(parsed.port),
            "--username", parsed.username or "postgres",
            "--dbname", (parsed.path or "/postgres").lstrip("/"),
            ".local/kairon-backup.dump",
        ],
        env=env,
        check=True,
    )
    print("Restore completed into .local/pg-restored")
PY
```

Restart `scripts/dev.py --data-dir .local/pg-restored --ops-state-dir .local/ops-primary` and verify existing workspaces load via `GET /v1/workspaces/<workspace_id>/snapshot`.

---

## 8. Model Rollback & `MODEL_NOT_ADMITTED` Fallback

Every model promotion and rollback is persisted in `ops_state.sqlite` (`ModelRegistryService`). Historical calculation snapshots remain immutable across promotions and rollbacks.

- **Rollback to prior admitted version:** call `ModelRegistryService.rollback_model(model_id, target_version="<prior-admitted-version>", reason="...")`.
- **Fallback to descriptive plan-only mode (`MODEL_NOT_ADMITTED`):** call `ModelRegistryService.rollback_model(model_id, target_version=None, reason="...")`.
- **Automatic gate protection:** any candidate failing `G0–G8` (including `G4` calibration, `G6` subgroup guardrails, or missing `G8` independent review) is automatically blocked (`decision = "BLOCKED"`) with diagnostic artifacts retained and serving locked to the prior admitted version or `DESCRIPTIVE_PLAN_ONLY` (`MODEL_NOT_ADMITTED`).

---

## 9. Outage Restart Recovery (No Manual Data Uploads)

After an unexpected process kill, host reboot, or network outage:

1. Restart the application against the same `--data-dir` and `--ops-state-dir`:
   ```bash
   uv run python scripts/dev.py --port 8000 --data-dir .local/pg-primary --ops-state-dir .local/ops-primary
   ```
2. Restart the ops runner against the same `--state-dir`:
   ```bash
   uv run python scripts/ops_daemon.py --state-dir .local/ops-primary --mode configured --poll-interval-seconds 60
   ```
3. `ops_daemon.py` automatically reads each feed's persisted cursor from `ops_state.sqlite`, catches up on missed records, skips any redelivered `(source_name, series_id, revision_id, payload_sha256)` duplicates (`0` duplicates), and clears degraded state once feeds succeed.
4. Run the controlled recovery self-test at any time (wholly offline, zero side effects):
   ```bash
   uv run python scripts/check_stage07_ops_recovery.py
   ```

---

## 10. Offline Judge Quick Start (Credential-Free Synthetic Route)

Judges and reviewers can run the entire connected coaching workflow, Stage 7 ops recovery harness, and paired H06 evaluation self-check completely offline with **zero API keys**:

```bash
# 1. Install dependencies & build frontend
uv sync --frozen
npm ci --prefix contracts --ignore-scripts
npm ci --prefix frontend
npm run build --prefix frontend

# 2. Populate synthetic ops telemetry (optional, enables HEALTHY /v1/ops/health)
uv run python scripts/ops_daemon.py --state-dir .local/ops-judge --mode synthetic --once

# 3. Launch the offline synthetic coaching workspace on loopback
uv run python scripts/dev.py --port 8000 --data-dir .local/pg-judge --ops-state-dir .local/ops-judge
# Open http://127.0.0.1:8000 in Chromium / Firefox / Safari

# 4. Run offline Stage 7 verification harnesses
uv run python scripts/check_stage07_ops_recovery.py
uv run python scripts/check_stage07_h06_harness.py --self-check
```

See also [First Slice API](FIRST_SLICE_API.md), [H06 Evaluation Protocol](H06_EVALUATION_PROTOCOL.md), and [Implementation Roadmap](IMPLEMENTATION_ROADMAP.md).
