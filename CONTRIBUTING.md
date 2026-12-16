# Contributing to Kairon Rift

Use English for every repository artifact and GitHub discussion. Read [AGENTS.md](AGENTS.md) and [PROJECT_STATE.md](docs/PROJECT_STATE.md) before selecting a task.

## Workflow

1. Choose one bounded item from [DEVELOPMENT_BACKLOG.md](docs/DEVELOPMENT_BACKLOG.md).
2. Create a focused branch. Use a separate worktree when parallel edits could overlap.
3. Read the owning specification and relevant shared contracts.
4. Implement a reviewable change. Preserve unrelated work and avoid generated-file edits when a source generator owns them.
5. Run the affected contract, backend, or frontend check while editing. Before handing off an integrated change, run `uv run python scripts/check_all.py` and inspect every reported result.
6. Review the diff. Explain the problem, changed behavior, evidence, and remaining limits in the commit or pull request.
7. Update the affected specification, project state, and AI workflow evidence when their facts changed.

The repository contains a runnable synthetic two-map workflow. Its tests establish the implemented behavior on fictional inputs; they do not establish model quality, source coverage, official tournament legality, or actual JetBrains use.

## Install, check, and run

Use **Python 3.12.14** and **Node.js 24.22.3**, recorded in `.python-version` and `.nvmrc`. Run these commands from the repository root:

```bash
uv sync --frozen
npm ci --prefix contracts --ignore-scripts
npm ci --prefix frontend
uv run python scripts/check_all.py
uv run python scripts/dev.py
```

The check script validates generated JSON schemas and TypeScript, runs the contract and real PostgreSQL workflow tests, builds the production client, checks documentation, and checks whitespace. The development runner then serves that client and the API at `http://127.0.0.1:8000`.

Without `RIFT_DATABASE_URL`, the runner uses the local PostgreSQL helper and preserves its data under `.local/postgres`. The validated bundled development server is PostgreSQL 16.2. If the helper has no binary for the host platform, supply a suitable PostgreSQL connection through `RIFT_DATABASE_URL`. Keep the connection value and local data outside version control. The fixed local actor and loopback server are for single-user development.

For a focused change, use the relevant command:

| Area | Check |
|---|---|
| Canonical contract validation | `uv run python -m pytest tests/contracts -q` |
| Backend transitions and persistence | `uv run python -m pytest tests/backend -q` |
| Generated JSON schemas | `uv run python scripts/generate_contracts.py --check` |
| Generated TypeScript | `npm run check --prefix contracts` |
| Client types and production build | `npm run build --prefix frontend` |
| Documentation | `uv run python scripts/check_docs.py` |

When canonical models change, follow [CONTRACT_TOOLCHAIN.md](docs/CONTRACT_TOOLCHAIN.md) to regenerate consumers; do not edit generated files by hand. [FIRST_SLICE_API.md](docs/FIRST_SLICE_API.md) describes supported commands and the synthetic fixture boundary. Record the exact environment and check results for each handoff; this procedure alone is not a clean-checkout verification record.

## Git and publication

The complete development checks passed with the bundled PostgreSQL helper on Linux and on macOS 26.2 arm64. The integration and browser checks start their own temporary database. For application development on hosts without a compatible wheel, use the external PostgreSQL route in the [README](README.md).

- Keep the repository private during development.
- Use concise English commit subjects that identify the change.
- Do not rewrite shared history or change visibility as part of routine cleanup.
- Before submission, review the current contest requirements, verify license headers and asset/data rights, and prepare the owner-authorized public release.
- Third-party license notices in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) apply to their identified components. Kairon Rift source code is governed by [LICENSE](LICENSE) (`AGPL-3.0-only`) and [NOTICE](NOTICE).

## License & SPDX Headers

All first-party Kairon Rift source code is licensed under `AGPL-3.0-only` (see [LICENSE](LICENSE) and [NOTICE](NOTICE)). Include the standard SPDX copyright header at the top of new first-party source files (after any shebang line and before module docstrings or imports):

- Python modules:

```python
# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
```

- TypeScript / JavaScript modules:

```ts
// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
```

Do not add first-party SPDX headers to generated contract files (`contracts/generated/*`) or vendored third-party files (such as `.agents/skills/caveman/*`).

## Data and evidence

Keep restricted match exports, credentials, license codes, private team information, and local IDE/session data outside version control. Use clearly labeled synthetic fixtures for portable tests. Preserve point-in-time semantics and provenance when adding real data adapters.

Record AI assistance from observed work: task, relevant inputs, output/diff, human corrections, actual check, and limits. Record JetBrains usage only when it occurred. Token counts or elapsed time need a stated measurement method and comparable baseline.

## Agent communication

Use the routing map to limit input context. Caveman can shorten chat output while preserving technical facts. Persisted specifications, code, comments, issue descriptions, and release material remain complete English. Read the skill only when it is needed; do not preload every skill and every specification.
