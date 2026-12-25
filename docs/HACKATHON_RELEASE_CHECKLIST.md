# Hackathon Pre-Submission Release Checklist

**Kairon Rift — Stage 8 Release Readiness** · **Status:** Pre-freeze checklist (do NOT tag or freeze until all boxes pass and the owner authorizes publication)

Use this checklist before making the repository public, deploying the judge demo, or submitting to the Cloud9 x JetBrains Hackathon (`2027-01-12 11:00 PST / 21:00 Europe/Kyiv`). Keep every claim bounded by executed evidence recorded in [AI_WORKFLOW_LOG.md](../AI_WORKFLOW_LOG.md) and [HACKATHON_SCOPE.md](HACKATHON_SCOPE.md).

---

## 1. License & IP Integrity (`C03`)

- [ ] **Exact AGPL-3.0-only license check:** Verify `/LICENSE` matches verbatim FSF GNU AGPLv3 (`SHA-256: 0d96a4ff68ad6d4b6f1f30f713b18d5184912ba8dd389f86aa7710db079abcb0`):

  ```bash
  shasum -a 256 LICENSE
  ```

- [ ] **GitHub license detection:** After switching repository visibility to public, confirm the GitHub `About` sidebar automatically detects `AGPL-3.0 license`.
- [ ] **Notices, trademarks & boilerplate:** Verify [NOTICE](../NOTICE), [README.md](../README.md) (`License, Commercial Use & Trademarks` section + Riot Games legal disclaimer), [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md), and `SPDX-License-Identifier: AGPL-3.0-only` headers on core source files remain accurate and intact.
- [ ] **No unauthorized assets or restricted data:** Re-verify zero unauthorized Cloud9, JetBrains, or Riot Games logos and zero restricted GRID archives, SQLite databases, `.rofl` replays, or `.env` files are tracked in Git:

  ```bash
  git ls-files | grep -Ei '(\.env($|\.)|\.sqlite|\.db$|\.jsonl\.zst$|\.rofl$|cloud9.*logo|jetbrains.*logo|riot.*logo)' || echo "CLEAN: 0 matches"
  ```

---

## 2. Secrets, JetBrains Proof & Clean-History Audit (`C01`)

- [ ] **Full-history read-only secret scan:** Scan all Git commits, blobs, and tracked `.idea` / `.junie` / `.air` files for API keys, private keys, tokens, passwords, or personal home paths (must return `0` secret hits):

  ```bash
  git rev-list --all | while read -r rev; do
    git grep -nEI \
      '(BEGIN [A-Z ]*PRIVATE KEY|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_-]{35}|RGAPI-[0-9a-fA-F-]{20,}|xox[baprs]-[0-9A-Za-z-]{10,}|/Users/[A-Za-z0-9._-]+/)' \
      "$rev" -- ':!*.lock' ':!package-lock.json' ':!uv.lock' || true
  done | sort -u
  ```

- [ ] **JetBrains proof & `.idea` hygiene:** Confirm tracked JetBrains configuration remains limited to non-personal proof artifacts (`.idea/vcs.xml`, `.idea/inspectionProfiles/profiles_settings.xml` when tracked, plus [JETBRAINS_WORKFLOW.md](JETBRAINS_WORKFLOW.md) and [AI_WORKFLOW_LOG.md](../AI_WORKFLOW_LOG.md)), while personal `.idea/workspace.xml`, shelf files, and caches remain untracked and ignored:

  ```bash
  git ls-files .idea .junie .air
  ```

- [ ] **English-only & whitespace hygiene:** Confirm clean-copy [scripts/check_docs.py](../scripts/check_docs.py) reports `PASS` with `0` errors and `git diff --check` exits `0`.

---

## 3. Clean-Clone & Standalone Wheel Cold-Start Verification (`C04`, `HG10`)

- [ ] **Fresh-clone install & launch:** Clone the release commit into a fresh temporary directory outside the working checkout and execute the exact documented commands from [README.md](../README.md):

  ```bash
  uv sync --frozen
  npm ci --prefix contracts --ignore-scripts
  npm ci --prefix frontend
  npm run build --prefix frontend
  uv run python scripts/check_all.py
  uv run python scripts/dev.py
  ```

- [ ] **Standalone wheel cold-start check:** Run [scripts/check_wheel_cold_start.py](../scripts/check_wheel_cold_start.py) and confirm it exits `0`, proving the built wheel packages `rift_oracle/hosted.sql` and all 8 `rift_oracle/synthetic_fixtures/*` resources and imports `rift_oracle.app`, `rift_oracle.fixture`, `rift_oracle.hosted`, and `rift_oracle.demo_guards` cleanly from a temporary directory outside the repository checkout:

  ```bash
  uv run python scripts/check_wheel_cold_start.py
  ```

- [ ] **UI & governance gates:** Confirm main production JS chunk stays `< 500 kB`, Visual System v1.1 CSS audit reports `0` undefined variables and `0` legacy `v0.4` / `bridge.css` imports, all PostgreSQL `pytest` suites pass, and all `12/12` Playwright suites pass.

---

## 4. Judge Demo Deployment & Security Activation

The public judge demo runs in multi-tenant `RIFT_MODE=hosted` (`HOSTED_TEAM`) using `docker-compose.yml` + `docker-compose.demo.yml` (Caddy HTTPS edge -> internal `nginx:8080` -> `api:8000`) with one isolated team and pre-activated `COACH` account (`EXPORT_STAFF`, `EXPORT_PLAYERS`, no `MEMBERSHIP_ADMIN`) per judge so concurrent judges never collide on replay sessions, scrims, or playbooks:

- [ ] **Configure hosted demo environment & per-client rate limiting on the VPS (`.env`, `0600`):**

  ```bash
  KAIRON_DEMO_DOMAIN=<your-subdomain>.duckdns.org
  KAIRON_DATA_DIR=/srv/kairon-data
  RIFT_MODE=hosted
  RIFT_HOSTED_ORIGIN=https://<your-subdomain>.duckdns.org
  RIFT_HOSTED_ENV=production
  RIFT_TRUST_PROXY_PROTO=1
  RIFT_KB_DB_PATH=/data/tier1_kb.sqlite
  RIFT_SCOUTING_DB_PATH=/data/scouting_stage02.sqlite
  RIFT_CATALOG_PATH=/data/riot/catalog.sqlite3
  RATE_LIMIT_ENABLED=true
  RATE_LIMIT_RPM=600
  RATE_LIMIT_HEAVY_RPM=20
  ```

- [ ] **Validate Caddyfile & verify per-judge isolation on the deployed HTTPS host:**
  - Validate `deploy/Caddyfile.demo` with `caddy validate` before starting; confirm host port `8080` is not published externally (only `80`/`443` on Caddy).
  - Confirm `GET /ready` returns `{"mode": "HOSTED_TEAM", ...}` over HTTPS and unauthenticated `GET /v1/auth/me` reports `authenticated: false` while `POST /v1/workspaces` rejects with HTTP `401`.
  - Confirm two pre-activated judge accounts (`provision-active-member`, role `COACH`, grants `EXPORT_STAFF,EXPORT_PLAYERS`, no `MEMBERSHIP_ADMIN`) sign in concurrently by email + password, keep isolated workspaces and independent `timed_replay` sessions, render Data Dragon portraits via `/v1/catalog/images/`, export Staff and Player briefs, and cannot access each other's teams (`404 NOT_FOUND`) or `/v1/team/members` (`403`).
  - Confirm `nginx` trusts only loopback + `172.30.0.0/24` (`set_real_ip_from`) so each judge's real IP gets its own `RATE_LIMIT_RPM=600` bucket, and excess traffic returns HTTP `429` (`error.code = "RATE_LIMITED"`) with `Retry-After`.
  - *(Optional alternative for single-workspace deployments: `DEMO_AUTH_ENABLED=true` + `READ_ONLY_DEMO=true` remain available as opt-in guards in [.env.example](../.env.example).)*
- [ ] **Credential handling & freeze:** Place judge email/password credentials strictly in the Devpost private judge instructions field. NEVER commit credentials to Git, `.env.example`, docs, screenshots, or the walkthrough video. Freeze `/srv/kairon-data` (with a verified backup) until judging ends (`2027-02-04 01:00 Europe/Kyiv`).
- [ ] **Public demo data-rights boundary:** Confirm the hosted judge demo serves only built-in `SYNTHETIC` fixtures + `Manual BO3/BO5` + public `Riot Data Dragon` and `Leaguepedia Cargo` (`CC BY-SA 3.0`) with visible attribution. NEVER deploy or expose restricted GRID archives (`stl-hackathon-2026-grid-starter`, GRID-derived `scouting_stage02.sqlite`, `kr-grid-02-frozen/`) or `NON_COMMERCIAL_RESEARCH_ONLY` Oracle's Elixir CSVs on a public demo server.

---

## 5. Submission Packet & Video Consistency (`C05–C08`, `HG01–HG11`)

- [ ] **Independent Junie Milestone Audit (`WF-118` / `WF-119`):** Confirm `WF-118` (`0 CRITICAL`) and remediation `WF-119` (`53613c8`) are merged on `main`, and re-verify before freezing if any additional code changes land after `WF-120`.
- [ ] **Judge Evaluation Guide CLI parity (`README.md`):** Confirm every documented judge flag in [README.md](../README.md#judge-evaluation-guide) (`--source-coaching`, `--source-root`, `--local-data`, `--grid-starter`, `--grid-series-id`, `scripts/refresh_riot_catalog.py`, `scripts/sync_all_data.py --once`) matches `--help` output on the release commit.
- [ ] **Public YouTube walkthrough (`C05`):** Verify the video is **under 3:00** (target **2:50**), in English, publicly viewable (or unlisted if permitted by the current Official Rules), matches actual deployed/local application behavior, and visibly preserves `MODEL_NOT_ADMITTED`, `SYNTHETIC`, and `MANUAL` provenance labels without overclaiming unverified win-rate lift or human coach validation (`human_coach_validation: NOT_RUN`).
- [ ] **AI Workflow Story (`C08`):** Verify the direct URL for the `Best AI-Powered Workflow Story` aligns strictly with dated evidence in [AI_WORKFLOW_LOG.md](../AI_WORKFLOW_LOG.md) and actual JetBrains PyCharm, Air, and Junie records (no fabricated token savings or unexecuted claims).
- [ ] **Governance locks intact (`G1–G6`):** Reconfirm `MODEL_NOT_ADMITTED`, `M01`/`M04`/`M08` `estimate: null`, `SCRIM_FEED_NOT_PROVISIONED`, `COORDINATE_FEED_NOT_PROVISIONED`, `PA37` (`OBSERVER_ONLY_REDACTED`), `AS_KNOWN_THEN`, `COACH` final authority, `human_coach_validation: NOT_RUN`, and `PENDING_CROSS_OS_MATRIX` remain accurately stated across UI, API, and submission text.
- [ ] **Official Rules archive:** Save a dated PDF/copy of the Devpost Official Rules and Submission Specifics outside Git at submission time for compliance records.

---

## 6. Release Freeze & Post-Judging Actions

- [ ] **Pre-deadline release tag (before `2027-01-12 21:00 Europe/Kyiv`):** After all checks above pass and the owner authorizes public release, create an annotated (or GPG-signed) release tag on the verified public submission commit:

  ```bash
  git tag -a v1.0-hackathon -m "Kairon Rift hackathon submission freeze (verified public snapshot)"
  git push origin v1.0-hackathon
  ```

- [ ] **Post-deadline freeze:** Freeze the submission branch/tag after `2027-01-12 21:00 Europe/Kyiv` so judges evaluate the exact audited snapshot until judging concludes.
- [ ] **Post-judging credential rotation (after `2027-02-03`, mid-February 2027):** Once judging and winner verification complete, revoke and rotate `DEMO_ACCESS_TOKEN`, `DEMO_ACCESS_USER`/`DEMO_ACCESS_PASSWORD`, and `DEMO_GATE_SECRET`, and shut down or re-provision the temporary judge demo host.
