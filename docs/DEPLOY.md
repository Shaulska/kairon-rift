# Self-Hosted Private Club Deployment Runbook

**Kairon Rift** · Opt-In Multi-Tenant Hosted Mode (`RIFT_MODE=hosted`)

This runbook covers private self-hosted deployment of Kairon Rift's single unified engine on a private host exposed over Tailscale HTTPS. Default local development (`scripts/dev.py` without `RIFT_MODE=hosted`) remains `LOCAL_LOOPBACK` single-user mode and requires no Docker or credentials.

---

## 1. Network & Trust Architecture

```mermaid
flowchart LR
    TS["tailscale serve (HTTPS :443, private tailnet)"] --> NGX["nginx:1.27-alpine (127.0.0.1:8080)"]
    NGX --> API["api:8000 (uvicorn hosted factory, non-root kairon)"]
    API --> DB["postgres:16-alpine (db:5432, internal bridge only)"]
    API --> INBOX["kairon_inbox (/var/lib/kairon/inbox, 0700)"]
```

Security invariants enforced by the stack:

- **Zero public ports:** `db` publishes no host ports; `api` publishes no host ports; `nginx` binds strictly to `127.0.0.1:8080:8080`.
- **Strict HTTPS boundary:** `RIFT_MODE=hosted` rejects non-HTTPS requests, mismatched `Host` headers, and mismatched `Origin` headers with `403 POLICY_DENIED`. `RIFT_TRUST_PROXY_PROTO=1` is set only behind the local `nginx` reverse proxy.
- **Unified PostgreSQL engine:** Hosted authority tables (`hosted.*` in [hosted.sql](../backend/rift_oracle/hosted.sql)) layer cleanly alongside the unified `public.rift_*` tables with `FORBIDDEN_TEAM` masked as `404 NOT_FOUND` across teams.
- **Hosted sessions.** The `__Host-kairon-team` cookie uses `Secure`, `HttpOnly`, `Path=/` and `SameSite=Lax` for top-level links from a judging portal. For POST, PUT, PATCH and DELETE, clients must send exactly one `Origin` matching `RIFT_HOSTED_ORIGIN`. Any supplied `Referer` must also match that origin. A missing Origin returns 403 even for a valid session.
- **Read boundary.** GET and HEAD do not set cookies or append PostgreSQL audit rows. Authentication attempts and team commands retain their audit trail. Expired Clash links disappear from reads immediately. The background sweep deletes them every minute while the application is running.
- **API documentation.** Hosted defaults return 404 for `/docs`, `/redoc`, `/docs/oauth2-redirect` and `/openapi.json`. The local development profile retains the documentation. Serve only the Vite build directory. The hosted static handler limits delivery to the four page entry points and supported files under `assets`, `brand` and `licenses`. Production source maps are disabled.
- **Governance boundaries preserved:** `MODEL_NOT_ADMITTED`, `M04`/`M08` `estimate: null`, `SCRIM_FEED_NOT_PROVISIONED`, `PA37` `TEAM` redaction, and `COACH` final authority remain enforced in hosted mode.

---

## 2. Environment & Secret Setup

Copy [.env.example](../.env.example) to `.env` (`chmod 0600 .env`; never commit `.env`) and populate strong values:

```bash
cp .env.example .env
chmod 0600 .env
```

Required hosted variables in `.env`:

```bash
POSTGRES_DB=kairon_rift
POSTGRES_USER=kairon
POSTGRES_PASSWORD=<generate-32-byte-random-password>

RIFT_MODE=hosted
RIFT_HOSTED_ORIGIN=https://<your-tailscale-node>.<tailnet>.ts.net
RIFT_HOSTED_ENV=production
RIFT_HOSTED_BUILD=0.1.0
RIFT_HOSTED_INBOX=/var/lib/kairon/inbox
RIFT_TRUST_PROXY_PROTO=1
```

Leave `RIFT_ROBOTS_DISALLOW=false` (the default) during Riot review. The public `/robots.txt` permits the overview, privacy and terms pages and discourages crawling `/v1/`. Set the flag to `true` for a private preview and recreate the API to apply the change. This requests site-wide crawl exclusion and adds `X-Robots-Tag: noindex, nofollow` to hosted responses except `/riot.txt`. The challenge remains directly accessible when configured. The site-wide rule can still discourage an automated reviewer from fetching it. Crawling preferences provide no access control.

Optional read-only external stores (Tier-1 Knowledge Base SQLite, Stage 2 scouting SQLite) can be bind-mounted `:ro` in [docker-compose.yml](../docker-compose.yml) and referenced via `RIFT_KB_DB_PATH` and `RIFT_SCOUTING_DB_PATH`.

---

### Optional staff Copilot

The default is deterministic chat. No new service or package is required. Both database initialization paths create `rift_copilot_quota` idempotently. A signed-in staff member can inspect `GET /v1/copilot/status` without spending a request or creating a counter.

| Server variable | Effect |
| --- | --- |
| `KAIRON_DEMO_LLM_PROVIDER` | Choose `gemini`, `anthropic` or `openai`. Leaving the provider or key empty disables the demo. |
| `KAIRON_DEMO_LLM_API_KEY` | Inject a server-only secret at runtime. Keep it out of source, rendered Compose output, diagnostics and browser configuration. |
| `KAIRON_DEMO_LLM_MODEL` | Optional provider model override. Check availability before enabling a paid demo. |
| `KAIRON_DEMO_LLM_FALLBACK_MODEL` | Optional second model on the same provider and key. Blank, malformed or identical IDs leave retries on the primary model. |
| `KAIRON_DEMO_LLM_DAILY_LIMIT` | Defaults to 25 and caps at 200 per team per UTC day, or per actor without a team. Invalid or nonpositive values disable the demo. |

Recreate the API service after changing these settings. Clear the provider and server key to disable the demo. Chat and transcription each reserve one slot atomically before the provider call, including failed attempts. BYOK, connection tests and deterministic questions spend no demo quota. At the cap, switch to BYOK or deterministic mode until midnight UTC.

| Provider and model reference | Default | Other suggestions | Transcription |
| --- | --- | --- | --- |
| [Google Gemini](https://ai.google.dev/gemini-api/docs/models) | `gemini-3.5-flash-lite` | `gemini-3.8-flash`, `gemini-4-neon` | BYOK reasoning presets use Flash-Lite for voice. Other Gemini requests use the configured model. |
| [Anthropic Claude](https://platform.claude.com/docs/en/about-claude/models/overview) | `claude-sonnet-5-6` | `claude-haiku-5-5`, `claude-opus-5-6` | Typing by default. Explicit opt-in to browser dictation or eligible demo voice for Claude BYOK. |
| [OpenAI GPT](https://developers.openai.com/api/docs/models/gpt-5.4-mini) | `gpt-5.4-mini` | `gpt-5.4`, `gpt-4.1-mini` | Fixed `gpt-4o-mini-transcribe` endpoint model |

Check the account and intended model before use. Test connection checks metadata and a small JSON generation with up to 128 output tokens. Provider charges can apply. Available suggestions do not establish account access, price or capability. See the [Gemini](https://ai.google.dev/api/models), [Anthropic](https://platform.claude.com/docs/en/api/models/retrieve) and [OpenAI](https://developers.openai.com/api/reference/resources/models/methods/retrieve) model lookup references.

For Gemini, set `KAIRON_DEMO_LLM_PROVIDER=gemini` and leave the model override blank to use `gemini-3.5-flash-lite`. Existing explicit overrides take precedence. Check the account before choosing a distinct fallback such as `gemini-3.1-flash-lite`. Gemini chat requests JSON output. Flash-Lite uses its default minimal thinking. Both `gemini-3.8-flash` and `gemini-4-neon` request low thinking and allow 8,192 output tokens for chat. Other Gemini chat configurations allow 4,096.

Chat and transcription allow at most one retry after a confirmed upstream 500, 502, 503 or 504 or a connection failure before transmission. The request must still be connected and have at least six seconds left after short jitter. Both attempts share the original deadline and demo reservation. Only demo requests can use a configured same-provider fallback on retry. Personal keys stay with the selected account. OpenAI transcription uses its dedicated transcription model throughout. Timeouts, throttling, authentication failures, redaction and safety blocks never trigger retries. Team quota exhaustion never calls a provider.

Require HTTPS for personal keys and preserve the trusted proxy scheme. Exclude `X-Kairon-LLM-Key`, request bodies and provider headers from logging and tracing. The browser holds the key in tab session storage. Use Clear key or sign out after use. The Copilot contacts only `generativelanguage.googleapis.com`, `api.anthropic.com` and `api.openai.com` over HTTPS. The transport pins an approved resolved address, rejects redirects and limits responses to 512 KiB. Test allows 25 seconds total including up to 10 for metadata. Transcription allows 20 seconds. Chat allows 25 seconds or 28 for the two Gemini reasoning presets. Keep warning logs restricted to transport counters, allowlisted categories and verification stages.

Use the free demo only for public or practice evaluation. Never send confidential scrims or private rosters through demo chat or demo voice. Check the voice label independently before recording, particularly when using Claude BYOK. Only use external providers for approved material. Chat can send conversation history, draft data, intent and carried notes. Transcription can send voice and workspace vocabulary. Browser dictation may use a separate browser vendor service even with deterministic chat. Use typed deterministic questions for material that must stay local. See [Staff Copilot](FIRST_SLICE_API.md#staff-copilot) for the data boundary, failure modes and recovery.

## 3. First-Time Migration & Team Provisioning

Build images and start PostgreSQL first:

```bash
docker compose build
docker compose up -d db
```

Run the idempotent offline schema migration (initializes unified `public.rift_*` tables, `hosted.*` tables, `hosted.release`, and private `0700` inbox):

```bash
docker compose run --rm api python -m rift_oracle.hosted_ops migrate
```

Provision your first team and issue the initial single-use `MEMBERSHIP_ADMIN` invite ticket (written atomically as `0600` JSON inside `/var/lib/kairon/inbox/`):

```bash
docker compose run --rm api python -m rift_oracle.hosted_ops provision-team \
  --team-id team-alpha \
  --team-label "Team Alpha" \
  --org-id org-alpha \
  --org-name "Alpha Esports" \
  --admin-email admin@alpha.example
```

Read the ticket file out-of-band from the private inbox volume and deliver the single-use `token` securely to the team administrator:

```bash
docker compose run --rm api ls -la /var/lib/kairon/inbox
docker compose run --rm api cat /var/lib/kairon/inbox/<ticket_id>.json
```

Start the API and loopback reverse proxy:

```bash
docker compose up -d api nginx
```

Verify readiness through loopback `nginx` (supplying the configured `Host` header):

```bash
curl -fsS -H "Host: <your-tailscale-node>.<tailnet>.ts.net" http://127.0.0.1:8080/ready
```

Expected response:

```json
{
  "release": "0.1.0",
  "schema": 1,
  "environment": "production",
  "mode": "HOSTED_TEAM"
}
```

The administrator redeems the invite in the **Accept invite** tab of Kairon Rift's sign-in screen (`POST /v1/auth/accept`), then invites coaching staff (`COACH`, `ANALYST`, `VIEWER`) via `POST /v1/team/invites`.

---

## 4. Private HTTPS Exposure via Tailscale Serve

Expose the loopback `nginx` listener strictly to your private Tailscale network (zero public internet ports):

```bash
tailscale serve --bg --https=443 http://127.0.0.1:8080
tailscale serve status
```

Confirm `RIFT_HOSTED_ORIGIN` matches the exact `https://<node>.<tailnet>.ts.net` URL served by `tailscale serve`.

---

## 5. Upload Bounds & Scrim Metadata Migrations

- **Edge limits.** Nginx keys both limits by the resolved client address. Keep forwarding restricted to loopback and the pinned internal network. In the Cloudflare-fronted demo overlay, [deploy/Caddyfile.demo](../deploy/Caddyfile.demo) validates `CF-Connecting-IP` strictly for official Cloudflare proxy ranges (`trusted_proxies_strict`), strips inbound `CF-Connecting-IP` and `X-Real-IP`, and forwards the single verified `{client_ip}` in `X-Forwarded-For`; [deploy/nginx.conf](../deploy/nginx.conf) then forwards that single `$remote_addr` as `X-Real-IP` and `X-Forwarded-For` so visitors behind one edge POP do not share the sign-in limit and untrusted peers cannot spoof forwarding headers. Recheck the Cloudflare CIDR list when Cloudflare publishes changes. The `/v1/auth/` bucket allows 10 requests per minute with a burst of 15, including session checks. Other API traffic allows 30 requests per second with a burst of 60. Both reject excess traffic with HTTP 429. The separate catalog image location skips these limits for portrait grids. Application limits still apply.
- **Response headers.** Caddy terminates TLS and sets HSTS. The hosted application supplies the single Content Security Policy. Only `img-src` permits `blob:` so authorized PNG and JPEG previews can render locally.
- **Proxy upload limit:** [deploy/nginx.conf](../deploy/nginx.conf) enforces `client_max_body_size 2m;` across all routes.
- **Application command bounds:** [app.py](../backend/rift_oracle/app.py) bounds standard JSON commands to `131072` bytes (`128 KiB`) and `/v1/scrims/import-csv` BYOD CSV imports to `_CSV_IMPORT_BYTES = 589824` bytes (`576 KiB`), safely within the `2m` proxy cap alongside `.rofl` header imports.
- **Idempotent schema upgrades:** Running `python -m rift_oracle.hosted_ops migrate` applies `Store.initialize()` idempotently — including `rift_scrim_match_metadata` columns (`draft_id`, `draft_order_known`, `ORACLES_ELIXIR_CSV` source check) — while parking and reopening `hosted.release` cleanly.

---

## 6. Backups, Disaster Recovery & Operational Maintenance

### 6.1. Encrypted / `0600` PostgreSQL Backup

Create restricted backups using `umask 077` so dump files are never group- or world-readable:

```bash
mkdir -p -m 0700 /srv/kairon/backups
(
  umask 077
  docker compose exec -T db pg_dump --exclude-table-data=public.rift_clash_riot_links -U "${POSTGRES_USER:-kairon}" -Fc "${POSTGRES_DB:-kairon_rift}" \
    > "/srv/kairon/backups/kairon_$(date -u +%Y%m%dT%H%M%SZ).dump"
)
```

Apply the same exclusion to any other database backup jobs. The ephemeral Riot cache must never be copied into a recovery target. Hosted restore truncates existing target links and omits source links. After recovery, obtain consent again before importing.

Encrypt the resulting `.dump` file at rest (for example with `age` or `gpg`) before copying to off-host backup storage.

### 6.2. Maintenance Park (`close-release`)

Park traffic cleanly before major maintenance or snapshot capture (causes `/ready` and `/v1/*` to fail closed with `503 UNAVAILABLE`):

```bash
docker compose run --rm api python -m rift_oracle.hosted_ops close-release
```

Re-open the release after maintenance by running `migrate`:

```bash
docker compose run --rm api python -m rift_oracle.hosted_ops migrate
```

### 6.3. Verified Disaster Recovery Reconciliation (`reconcile-restore`)

To promote or recover onto a distinct replacement PostgreSQL database while enforcing monotonic audit checkpoints, deletion tombstones, member revisions, and command receipts:

1. Run `migrate` against the fresh replacement PostgreSQL database (establishing a distinct `installation` ID with matching `environment` and `build`).
2. Verify audit integrity on the authoritative database:

```bash
docker compose run --rm api python -m rift_oracle.hosted_ops verify-audit
```

3. Run `reconcile-restore` targeting the replacement database (`RIFT_DATABASE_URL` = target, `--authority-url` = authoritative source):

```bash
docker compose run --rm api python -m rift_oracle.hosted_ops reconcile-restore \
  --authority-url "postgresql://kairon:<pw>@<authority-host>:5432/kairon_rift" \
  --authority-inbox /var/lib/kairon/inbox
```

`reconcile-restore` acquires `REPEATABLE READ` + `LOCK TABLE hosted.release IN EXCLUSIVE MODE NOWAIT` on the authority, verifies history monotonicity (`409` on any tampered audit row, missing checkpoint, resurrected workspace, or reverted `REMOVED` member), copies the fixed unified + hosted table inventory via PostgreSQL `COPY`, wipes all `hosted.sessions`, cancels `PENDING` `hosted.tickets`, marks the target release ready, and logs a `reconcile` audit checkpoint.

### 6.4. Workspace Deletion, Audit Retention & Session Revocation

- **Workspace deletion with tombstone & replay protection:**

```bash
docker compose run --rm api python -m rift_oracle.hosted_ops delete-workspace \
  --team-id team-alpha \
  --workspace-id <workspace_id>
```

Removes `rift_workspaces`, `rift_contexts`, `rift_decision_ledger`, and workspace-scoped `rift_commands`, replaces the `workspace.create` receipt with `{"deleted": true}`, writes a `hosted.deleted` tombstone, invalidates active team sessions, and records a hashed `delete` audit entry.

- **Audit log retention rotation (minimum 30 days):**

```bash
docker compose run --rm api python -m rift_oracle.hosted_ops retire-audit --retention-days 30
```

- **Session revocation & staff offboarding:**
  - Any user can inspect and terminate individual sessions or all sessions from the topbar **Sessions** popover (`GET /v1/auth/sessions`, `POST /v1/auth/end`).
  - A `MEMBERSHIP_ADMIN` immediately revokes all active sessions for a staff member by setting `status` to `"SUSPENDED"` or `"REMOVED"` via `PATCH /v1/team/members/{member_id}`.
  - Completing password recovery (`POST /v1/auth/recover` + `POST /v1/auth/reset`) rotates the password hash and invalidates all prior sessions immediately.

---

## 7. Public Judge Demo Overlay (`docker-compose.demo.yml`)

See [Riot product review](RIOT_PRODUCT_REVIEW.md) for the public pages, optional temporary site proof, anonymous acceptance checks and hosted practice restrictions. These notices describe the specific Kairon Rift demonstration operated by the owner. Other operators must review the content and contact information before making their own installation available.

### Public preparation and player sync

The overlay enables anonymous preparation by default. Verify the [public stage generation and guest routes](FIRST_SLICE_API.md#public-competitive-free-tier-and-clash-preparation) before enabling it. Keep `RIFT_RIOT_SYNC_ENABLED` pinned to false in the overlay. Neither Compose file forwards `RIFT_RIOT_API_KEY`. Never provision Development or Personal Keys on the public host. The [application packet](RIOT_PRODUCTION_APPLICATION_PACKET.md) separates local verification, site verification and any future production release.

Run `python -m rift_oracle.hosted_ops migrate` in the new API image before serving the new routes. Migration creates the team-scoped link table even with sync off. Anonymous `GET /v1/clash/riot-sync/status` must report `RIOT_KEY_PENDING_PRODUCTION` with the free tier enabled. An unauthenticated link list must return 401. Disabling refresh preserves team list and deletion access. Enforce deletion and allow the expiry sweep to continue during suspension. Avoid logging request bodies and upstream URLs.

### HTTPS overlay

For a dedicated HTTPS judge demo host with automatic Let's Encrypt certificates via Caddy and read-only public Leaguepedia + Data Dragon stores:

1. Sync public data outside Git on the host using the runtime-only environment (no `pgserver` required on Linux ARM64):

```bash
uv sync --frozen --no-dev
uv run --no-dev python scripts/sync_all_data.py --once --data-dir /srv/kairon-data
sudo chown -R 10001:10001 /srv/kairon-data
```

Container user `kairon` runs with pinned UID/GID `10001:10001`, so `/srv/kairon-data` retains `0700`/`0600` permissions (never `chmod 777`) when mounted read-only at `/data:ro`.

2. Validate [deploy/Caddyfile.demo](../deploy/Caddyfile.demo) and launch the overlay (publishes only `80`/`443` on Caddy; removes host port `8080` from `nginx`, proxies strictly over `kairon_internal` `172.30.0.0/24`, and permanently redirects `www.${KAIRON_DEMO_DOMAIN}` plus optional `KAIRON_DEMO_LEGACY_DOMAIN` to `https://${KAIRON_DEMO_DOMAIN}`):

```bash
docker compose -f docker-compose.yml -f docker-compose.demo.yml run --rm --no-deps caddy \
  caddy validate --config /etc/caddy/Caddyfile
docker compose -f docker-compose.yml -f docker-compose.demo.yml up -d --build
```

The [patch registry worker](../backend/rift_oracle/patch_registry.py) reads the public [Riot Data Dragon index](https://ddragon.leagueoflegends.com/api/versions.json) at startup and every 24 hours. It retries failures after an hour. Only the worker can write the dedicated kairon_patches volume. The API reads it through RIFT_OPS_STATE_DIR. Leave this override unset for the demo default. If a separate operator store is already mounted, keep its path and consolidate sources explicitly. Never point this job at a private ops database.

For a rolling update, build both images first. Start the worker and check the first successful batch before recreating the API. When the proxy files are unchanged, reload Nginx if the API address changes.

```bash
docker compose -f docker-compose.yml -f docker-compose.demo.yml build api patch-registry
docker compose -f docker-compose.yml -f docker-compose.demo.yml up -d --no-deps patch-registry
docker compose -f docker-compose.yml -f docker-compose.demo.yml logs --tail 5 patch-registry
docker compose -f docker-compose.yml -f docker-compose.demo.yml up -d --no-deps api
docker compose -f docker-compose.yml -f docker-compose.demo.yml exec -T nginx nginx -s reload
```

For WF-170 and later changes to either proxy file, use the following steps in place of the last two commands above after release approval. Both files use single-file bind mounts. A reload alone can retain an earlier file after replacement. Validate with the running API available for Docker DNS, then recreate all three services.

```bash
docker compose -f docker-compose.yml -f docker-compose.demo.yml run --rm --no-deps nginx nginx -t
docker compose -f docker-compose.yml -f docker-compose.demo.yml run --rm --no-deps caddy caddy validate --config /etc/caddy/Caddyfile
docker compose -f docker-compose.yml -f docker-compose.demo.yml up -d --no-deps --force-recreate api nginx caddy
```

Verify `/ready`, the four public pages, one CSP header per page, the configured Riot challenge and the hosted documentation 404s at the HTTPS edge. Confirm that the intended free tier and robots settings survived recreation. Run the [anonymous review check](../scripts/check_riot_review.mjs) before inviting reviewers.

Confirm that authenticated GET /v1/patch-regimes returns configured=true, exactly one active reset and the expected newest published build. Check the worker log's checked_at separately from the first observation timestamps. The calendar mapping covers Data Dragon majors 15–24 through the current UTC year. Kairon treats X.01 as the season boundary. The version list does not establish patch release dates, competition adoption, disablements or model admission. A failed import leaves the last complete transaction available. This job requires no Riot API key and imports no SoloQ records.

3. Provision isolated per-judge `COACH` accounts (`EXPORT_STAFF` and `EXPORT_PLAYERS`, without `MEMBERSHIP_ADMIN`, immediately active with no 24-hour ticket expiry; password supplied strictly via stdin):

```bash
printf '%s\n' "$JUDGE_PASSWORD" | docker compose -f docker-compose.yml -f docker-compose.demo.yml \
  exec -T api python -m rift_oracle.hosted_ops provision-active-member \
    --team-id judge-01 \
    --team-label "Judge 01" \
    --org-id org-judges \
    --org-name "Hackathon Judges" \
    --email judge01@demo.invalid \
    --display-name "Judge 01" \
    --role COACH \
    --grants EXPORT_STAFF,EXPORT_PLAYERS \
    --password-stdin
```
