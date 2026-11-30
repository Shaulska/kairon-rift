# First Synthetic Workflow — Verification Record

**Date:** 2026-11-30, Europe/Kyiv session date. **Application:** 0.1.0. **Scope:** the implemented local synthetic workflow, not the complete product specification.

## Observed environment

| Component | Observed version or configuration |
|---|---|
| Python / uv | 3.12.14 / 0.13.9 |
| Node.js / npm | 24.22.3 / 11.19.1 |
| API / core validation | FastAPI 0.141.1 / Pydantic 2.13.4 |
| PostgreSQL | Real 16.2 server from pgserver 0.1.4; loopback TCP, generated SCRAM credentials |
| Web client | React 19.3.1 / TypeScript 7.0.2 / Vite 8.4.0 |
| Browser automation | Playwright 1.62.1, Chromium 158.0.8127.0 |
| Browser runtime source | Official `@sparticuz/chromium` npm package 158.0.0 in the local QA environment |
| Execution | Linux development environment; local single-user actor; isolated test databases |

Exact application dependencies are locked in `uv.lock` and the two npm lockfiles. The standard Playwright browser download returned HTTP 403 in this environment. Browser checks therefore used the npm-distributed Chromium runtime with its documented executable and launch arguments. That QA package is not an application dependency. The default browser check uses Playwright's installed Chromium; `RIFT_BROWSER_EXECUTABLE` and the JSON-array `RIFT_BROWSER_ARGS` variables allow an explicitly supplied runtime.

Unix-domain socket creation was rejected by the execution environment. The database helper uses loopback TCP instead. This remains real PostgreSQL. Tests do not replace transactional storage with an in-memory mock.

## Executed checks

| Check | Result and boundary |
|---|---|
| Core contract suite | PASS: 14 test functions, including valid and invalid fixture cases and semantic invariants |
| Backend integration suite | PASS: 15 test functions against real PostgreSQL, including an actual database process restart |
| Client types and production build | PASS: `npm run build --prefix frontend` |
| Browser workflow | PASS: eight scenario groups in `scripts/check_browser.mjs`; both maps completed through the client and API |
| Responsive checks | PASS: review view at 1024×768 and 390×844 with no document horizontal overflow |
| Browser script errors | None observed during the checked workflow |
| Clean installation | PASS: fresh source copy, new virtual environment, both locked npm installs, complete check runner and browser scenario |
| Browser-runner isolation | PASS: an occupied configured port fails before making any request to the existing service; the report records FAIL rather than retaining an old PASS |

The integrated `uv run python scripts/check_all.py` run passed: **29 Python tests and 32 subtests**, both generation checks, client type/build checks, documentation, and whitespace. The documentation result at that checkpoint covered 33 Markdown files, 365 relative links, and six JSON examples with zero errors. Later documentation-only updates are checked again without representing a new application experiment. A single upstream Starlette/httpx deprecation warning appears in the Python integration run; it does not fail the tests.

The clean-install checkpoint copied only version-control-eligible source files into a new directory, then ran `uv sync --frozen`, both documented `npm ci` commands, and the complete check runner. The new staged-whitespace gate found an extra blank line at the end of pyproject.toml; it was corrected in both source copies. The repeated final check passed, including 33 Markdown files, 377 relative links and six JSON examples. The corrected browser runner then passed its occupied-port negative case and the full two-map scenario from that clean installation. Application source bytes matched the implementation checkout; later changes record evidence and publication only.

## Verified behavior

1. **Shared contracts:** the eight core roots have generated JSON Schema and TypeScript declarations. Eighteen named invalid fixtures and additional invariant checks reject malformed identities, booleans used as integer versions, inconsistent null reasons, nested extra fields, invalid time ordering, and unsupported numeric claims. Duplicate JSON keys and non-finite numbers are rejected at ingress.
2. **Draft and authority:** a complete 20-action draft commits through the API. Concurrent commands using the same expected version cannot both commit. An exact idempotent retry returns its original snapshot; conflicting key reuse fails. Locking a draft creates a proposed plan, and a separate coach action activates it.
3. **Timing and knowledge:** unknown prerequisites produce a check rather than an action option. At 09:00 the fixture admits a plan-derived preparation option; changed conditions revoke it. At 20:00 the map result is not yet available. At 20:01 its disclosed event allows confirmation and review.
4. **Decision records:** coach acceptance leaves execution UNKNOWN. Directly seeking to the end cannot invent advice that was never evaluated during its open window. Current-pass review counts exclude earlier replay generations.
5. **Context and history:** a rewind keeps the branch, changes the execution generation, and removes future advice from the current projection while retaining audit history. The semantic hash includes admitted event provenance/availability and excludes undisclosed future events. Full contexts retain instance identity and are retrievable as immutable records.
6. **Series adaptation:** map 1 review carries confirmed picks into the custom next-map restriction, leaves prior bans available, and produces an inactive proposed plan. Completing the second draft creates a new plan version; explicit activation is still required. The second result completes the synthetic 2–0 series.
7. **Recovery:** a browser reload restores the server-backed workspace. A simulated network failure pauses commands until refresh succeeds. PostgreSQL restart preserves committed state.

## Findings corrected during review

| Finding | Correction and evidence |
|---|---|
| Old advice could appear after rewind | Current projections filter by generation and creation cursor; integration/browser regressions cover rewind |
| Earlier rehearsal responses affected current review | Review metrics now use the current generation; old responses remain audit evidence |
| A direct jump to completion implied earlier advice | Review distinguishes evaluated options from retrospective fixture observations |
| A revised map-2 proposal reused a plan version | Plan versions increase independently of map number, and earlier proposals are retained |
| Semantic hash omitted part of the admitted event basis | Normalized provenance, visibility, availability and payload enter the admitted-prefix hash |
| Mobile navigation overflowed at 390px | Removed duplicated pseudo-element labels; repeated browser viewport assertion passed |
| Browser test could accept another server's health response | Select an ephemeral port, reject an occupied configured port, and require the owned child's successful bind before health readiness |
| Browser cleanup could be skipped or retain an old success report | Nested bounded cleanup and RUNNING/FAIL reporting; final PASS follows successful browser/API shutdown |

## Reproduce

Use the root [README](../README.md) installation sequence, then:

```bash
uv run python scripts/check_all.py
npm exec --prefix frontend -- playwright install chromium
node scripts/check_browser.mjs
```

`check_all.py` checks JSON Schema drift, TypeScript drift, Python contracts/integration, client type/build output, documentation, and both working-tree and staged whitespace. `check_browser.mjs` selects an unused local port, starts its own isolated PostgreSQL/API process, exercises the client, writes a JSON report and screenshots under ignored `.test-artifacts`, and stops its server. It will not use an existing service at an occupied explicitly configured port. Browser artifacts are diagnostic execution output, not evidence of coach acceptance or a user study.

## Not established

No real GRID snapshot was imported or audited. There is no trained or validated forecast, measured recommendation benefit, official tournament ruleset verification, arbitrary source correction support, branch-fork implementation, asynchronous inference service, shared authentication, or authorized live feed. JetBrains use on the owner's device has not been observed. Runtime portability beyond the recorded environment, accessibility conformance, production performance, and professional coach usability have not been evaluated.

The fixture deliberately uses fictional teams and champions and an explicit custom Fearless rule profile. ModelResult remains `NO_RECOMMENDATION` with a null estimate and `MODEL_NOT_VALIDATED`; the working timing option is grounded in the activated plan. These checks establish the connected mechanism, not strategic optimality.
