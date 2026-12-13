# Competitive Integrity — Modes, Access and Permitted Use

**Kairon Rift — Competitive Strategy Intelligence** · v0.5 · 2026-12-07

Status: proposed usage rules and verification register. Public terms below were read on 2026-11-30 and updated on 2026-12-07 (`ADR-013`, `WF-100`) to cover Tier-1 Knowledge Base adapters, `PRO_PLAYER_SOLOQ`, and private club `.rofl` scrim metadata. Individual permissions, product registration and a particular league's rules remain unverified. This document does not declare live use approved.

Related documents: [DATA_ARCHITECTURE.md](DATA_ARCHITECTURE.md), [DRAFT_FORGE_AND_KNOWLEDGE_BASE.md](DRAFT_FORGE_AND_KNOWLEDGE_BASE.md), [DATA_AUDIT.md](DATA_AUDIT.md), [LIVE_CORE.md](LIVE_CORE.md), [STRATEGIC_AGENT.md](STRATEGIC_AGENT.md), [HACKATHON_SCOPE.md](HACKATHON_SCOPE.md).

## 1. Purpose

Kairon Rift's full concept includes dynamic coaching assistance. Each real use requires established sources, information, users, mode and delivery method. Telemetry access, permission to analyze it and permission to use an output during competition are separate conditions.

The coach's final decision is a product principle. It does not itself authorize every live scenario. AUTHORIZED_LIVE is a name for an already verified context, not a permission grant. In official tournament stage matches, third-party software is prohibited on stage (coaches bring paper notes only); Kairon Rift's operational coaching workflow is therefore designed for **pre-match Draft Prep (including Draft Forge), scrim/replay review, and tournament-permitted between-map preparation**.

The competition demonstration uses preparation, draft simulation and historical replay. The architecture retains future modes subject to their applicable conditions.

## 2. Reviewed primary sources

### 2.1. Competition data

[GRID starter LICENSE.md](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter/blob/main/LICENSE.md), Sections 2–6, permits participant use for the competition project within the Hackathon Period, including judging. Distribution, commercial use, post-period use and models outside the project are restricted. Demonstrations may use outputs and small necessary excerpts. AI usage must account for service terms and available opt-out settings. When the license ends, use must cease; deletion is not required by default unless written notice requires otherwise.

This is a brief summary; the original license controls. Data copies and derivatives are checked by classification and purpose, not only extension.

### 2.2. Riot general policies

[Riot General Policies](https://developer.riotgames.com/policies/general) address registration/audit of third-party products, unfair advantage and preservation of player choice. Evaluate each integration against current policy and product status.

### 2.3. League of Legends policies

[League of Legends Developer API Policy and Game Policy](https://developer.riotgames.com/docs/lol) restrict session-specific information unknown to the player, dictating choices, hidden information and alternatives to official ranked ratings. Kairon Rift needs an evaluation of its actual coach/replay/live use case; private training or coach consent is not an automatic exemption from Riot rules.

The internal professional-team strength estimate in M01 is not positioned as official player MMR or a new ranked ladder. This is a design purpose boundary; permission to publish/use a specific product requires separate verification.

### 2.4. Tournament rules

For the selected league/event, obtain a dated/versioned primary ruleset covering staff device/data access, player communication, between-map analysis, spectator permissions and training conditions. No single verified ruleset covering every league exists in this iteration. Oracle configuration cannot substitute for that verification.

### 2.5. Knowledge Base, Pro SoloQ & Private Scrim Metadata (`ADR-013`)

- **Oracle's Elixir (Phase B2 MVP):** Permitted strictly for non-commercial research and MVP preparation (`license_tag: "NON_COMMERCIAL_RESEARCH_ONLY"`). Must remain isolated behind a pluggable adapter and never be bundled into public repositories or commercial offerings without separate licensing.
- **Leaguepedia (Cargo API):** Requires CC BY-SA 3.0 attribution and adherence to published request rate limits.
- **Riot `Account-V1` / `Match-V5` (`PRO_PLAYER_SOLOQ`, Phase B4):** Scoped strictly to verified active Tier-1 pro-player accounts (`LCK/LPL/LEC/LCP/LCS`). Automated polling requires an approved Riot Developer Portal production key; 24-hour development keys are permitted only for local developer verification and never committed or deployed.
- **Private Club Scrim Metadata (`.rofl` header / JSON, Phase B4):** Parses only unencrypted match-header metadata locally on the team's server, enforces strict `owner_team_id` isolation, and prohibits cross-team pooling or third-party upload. Does not replace or establish live scrim telemetry admission (`SCRIM_FEED_NOT_PROVISIONED`).

## 3. Mode matrix — proposed behavior

| Mode | Intended function | Required before enabling |
|---|---|---|
| PRE_MATCH | Historical scouting, plans, scenarios | Source rights, cutoff, permitted displayed artifacts |
| DRAFT_SIMULATION | Manual/historical picks and bans | Verified ruleset; explicit distinction from official session |
| REPLAY | Historical event reveal and plan evaluation | Authorized history, perspective, replay/synthetic labels |
| BETWEEN_GAMES | Completed-map review and next plan | Confirmed available outcome and admissible series information |
| POST_MATCH | Post-match analysis | Rights, privacy, immutable prior forecasts |
| SCRIM | Staff monitor of training-plan conditions and timestamped review | Verified training source, relevant parties' consent, authorized audience, platform rules and field-level perspective |
| DELAYED_ANALYSIS | Authorized delayed-stream analysis | Provider terms, known/unknown delay, permitted audience |
| AUTHORIZED_LIVE | Dynamic assistance in an explicitly authorized setting | Verified source, product and competition permissions for the specific function/audience |

This does not claim that these modes are already authorized or implemented. Individual capabilities can have different outcomes, such as permitting historical reports while prohibiting live display of some fields.

## 4. Capability policy

Enforce mode and audience on the server before sending a browser projection, derived recommendation, evidence link or export. The same rule applies after a reconnect and when another staff member opens a shared URL. TEAM evidence requires a team-visible derivation chain. Private scrim observer material is available only under its separately admitted audience and purpose.

A starter archive supports retrospective analysis within its terms. GRID Open Access describes a five-minute delay for its live series data. A fresh local receipt does not establish current play or entitlement to a particular match. Official-match assistance is disabled by default. Enabling an individual function requires the dated event rules, source grant, audience and allowed communication method. Apply the event rules separately to use between games. [Riot Open Access](https://lolesports.com/en-US/news/build-with-official-league-of-legends-esports-data) · [Riot example of competition-specific coach communication](https://lolesports.com/en-PH/news/introducing-coach-comms-in-the-lcp)

A policy contains policy_id/version, source/license references, purposes, modes, audience/roles, perspective scopes, permitted fields/derivations, model-use restrictions, allowed exports, valid_from/valid_until, evidence_of_permission and review status.

permission_status: UNKNOWN, VERIFIED, DENIED, EXPIRED. VERIFIED applies to a particular purpose/mode/audience/content/time combination. It does not automatically cover another project, source, role or advice type.

Evaluation returns allowed capabilities plus reason_codes. Without a verified basis, the dependent capability is unavailable. This is the project's access-control design, not a description of external systems.

Checks apply at ingestion, feature construction, model execution, result publication and export. Permitted input does not automatically imply permitted output.

## 5. Perspective and derived features

TEAM perspective names a specific team_id. OBSERVER scope requires separate permission. A field with unknown visibility is not assumed known to a player or coach.

A derived feature inherits restrictions from all its inputs. Hidden position must not influence supposedly safe advice through an invisible feature even if coordinates are omitted from the UI. Evaluate the full lineage.

Review separates AS_KNOWN_THEN and CORRECTED_RECONSTRUCTION. The latter may explain what actually happened but does not establish that a participant could know it at decision time.

## 6. Data, code and models

| Artifact | Project handling rule |
|---|---|
| Original independent code | Separate project license; do not conflate with source licenses |
| Raw/extracted records | Restricted storage with policy and terms; no automatic public-repository inclusion |
| Features/databases/caches | Retain provenance, restrictions and reconstructability checks |
| Trained/evaluated models | Check allowed purpose, provenance and permitted period |
| Screenshots/reports/demo | Permitted outputs and necessary scope; separate export check |
| Synthetic fixtures | Original provenance and prominent label; no evidence of real tendencies |
| Logs | Minimal metadata/references; no concealed source-stream copying |

When permission expires, the service disables relevant access and dependent computation. Retention/deletion follows specific terms; there is no universal promise to delete or use every artifact indefinitely.

An application repository's open-source license does not make an included third-party dataset open data. Public builds receive only permitted artifacts and, where allowed, a reproducible way to obtain data.

## 7. Component and research-target provenance

Each Kairon Rift component records purpose, code/input provenance, licenses, feature definitions and evaluation method. Sources, trained weights and databases are admitted to a particular use after rights/restriction checks. A component description does not establish implementation, authorship or test results.

A research target must correspond to the coaching question. Predictive quality for an intermediate metric does not prove effectiveness of a map/series decision. Strong claims require completed evaluation for the stated target and conditions. Public quality evidence excludes keys and private data.

## 8. AI usage and the workflow log

Documentation uses project texts and public rules. This iteration did not import source match exports or transmit them to AI.

Before restricted data is used with an external service, record permitted processing, retention/training settings and submitted content scope. LLM use is not required for mathematical computation or the main card.

[AI_WORKFLOW_LOG.md](../AI_WORKFLOW_LOG.md) records tasks, AI contribution, human decisions and actual checks. It must not mirror raw datasets, secrets or private training information. The public case study uses permitted evidence.

## 9. Coach commands and execution boundary

Oracle displays alternatives in the coach workspace. ACCEPTED records user intent. The system does not send gameplay commands, control the client or present acceptance as execution.

Any future integration transmitting information to other people/devices needs its own audience, channel and permission contract. This specification grants no general authorization for such transmission.

## 10. Verification register

| ID | Verification target | Current status | Required evidence |
|---|---|---|---|
| CI01 | Public competition terms | REVIEWED_PUBLIC_TEXT | Current recheck before submission |
| CI02 | Starter-dataset license | REVIEWED_PUBLIC_TEXT; first audit scope recorded | [GRID_SOURCE_ADMISSION](GRID_SOURCE_ADMISSION.md) links pinned terms, participant basis, current period and external-data handling; later uses require their own check |
| CI03 | Riot product registration/audit | NOT_VERIFIED | Status record and approved scenario |
| CI04 | Actual live source | NOT_VERIFIED | Access, delay, permitted fields/purposes |
| CI05 | Specific league/tournament | NOT_VERIFIED | Current primary rules and applicable permissions |
| CI06 | Scrim permissions | NOT_VERIFIED | Consents and mode conditions |
| CI07 | Public artifacts | NOT_RUN | Reviewed inventory of actual outputs |
| CI08 | Component and target provenance | NOT_RUN | Inventory of components, data, models, research targets and rights |
| CI09 | Enforcement tests | NOT_RUN | Server, cache, lineage and export test results |

REVIEWED_PUBLIC_TEXT is not APPROVED_PRODUCT. Assign the review owner and next review date when approaching the corresponding integration.

## 11. Verifiable scenarios

- Requesting the same estimate under another perspective cannot receive the previous perspective's cache.
- An expired policy blocks new use of dependent model/data artifacts.
- An AUTHORIZED_LIVE UI flag without server permission is rejected.
- Changing team or user role rechecks access.
- Export does not accidentally include raw events or private scrim identifiers.
- Accepted advice produces no game-client command.
- AS_KNOWN_THEN does not receive a correction published later.
- An unverified official ruleset is not marked VERIFIED.
- A synthetic example is not displayed as measured Cloud9 statistics.

These are future test criteria, not checks completed by writing this document.

## 12. Updating rules

Source and competition rules may change. The policy registry retains URL, reading date, applicable version/period and the basis of each permission. Material changes recheck affected capabilities, revoke incompatible permissions and preserve decision history.

Neither a competition article nor this specification confirms availability of all data or permission for all future functions. Open questions remain visible and are not filled with assumptions merely to make a document appear complete.
