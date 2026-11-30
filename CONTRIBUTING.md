# Contributing to Rift Oracle

Use English for every repository artifact and GitHub discussion. Read [AGENTS.md](AGENTS.md) and [PROJECT_STATE.md](docs/PROJECT_STATE.md) before selecting a task.

## Workflow

1. Choose one bounded item from [DEVELOPMENT_BACKLOG.md](docs/DEVELOPMENT_BACKLOG.md).
2. Create a focused branch. Use a separate worktree when parallel edits could overlap.
3. Read the owning specification and relevant shared contracts.
4. Implement a reviewable change. Preserve unrelated work and avoid generated-file edits when a source generator owns them.
5. Run the smallest meaningful verification. Documentation currently supports `python3 scripts/check_docs.py` and `git diff --check`.
6. Review the diff. Explain the problem, changed behavior, evidence, and remaining limits in the commit or pull request.
7. Update the affected specification, project state, and AI workflow evidence when their facts changed.

Application, model, and integration commands will be added with their implementations. Do not report documentation checks as product tests.

## Git and publication

- Keep the repository private during development.
- Use concise English commit subjects that identify the change.
- Do not rewrite shared history or change visibility as part of routine cleanup.
- Before submission, review the current contest requirements, choose and add the project license, verify asset/data rights, and prepare the owner-authorized public release.
- Third-party license notices apply to their identified components. They do not set the license of all Rift Oracle files.

## Data and evidence

Keep restricted match exports, credentials, license codes, private team information, and local IDE/session data outside version control. Use clearly labeled synthetic fixtures for portable tests. Preserve point-in-time semantics and provenance when adding real data adapters.

Record AI assistance from observed work: task, relevant inputs, output/diff, human corrections, actual check, and limits. Record JetBrains usage only when it occurred. Token counts or elapsed time need a stated measurement method and comparable baseline.

## Agent communication

Use the routing map to limit input context. Caveman can shorten chat output while preserving technical facts. Persisted specifications, code, comments, issue descriptions, and release material remain complete English. Read the skill only when it is needed; do not preload every skill and every specification.
