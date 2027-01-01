# Connected Synthetic Workflow API

This document describes the bounded first implementation. It includes the original fictional two-map fixture and additional BO3/BO5 rehearsals under versioned custom global Fearless rules. It does not establish official tournament legality, real match knowledge, or a validated model.

## Staff Copilot

The deterministic **Evidence Inspector · Read-only** remains a separate series tool. **Kairon Agent** opens in a resizable right pane at 1024 CSS pixels and above and in a modal sheet below that width. The tab remembers each staff identity's chosen width. The pane takes 320–520 pixels and leaves at least 448 for the board. At 1024–1180 pixels, opening the pane temporarily collapses the rail to 64 pixels. The coach can expand it immediately. Four shorter shortcuts retain the same actions after the first turn. Both layouts use grid-free Zero-Black Sapphire Dark with Ice-Cyan controls. A4 print and DOC keep white paper. Staff tactical card PNG and JPEG use a fixed dark palette and the same `kairon-staff-draft` filename stem as DOC.

Kairon Agent requires local loopback access or a signed-in staff session. All five routes require `workspace.read`. Anonymous hosted requests return 401 with either Free Tier setting. The existing guest questions stay separate. A workspace ID triggers a team ownership check before any provider call or quota reservation.

| Request | Behavior |
| --- | --- |
| GET `/v1/copilot/status` | Returns supported providers, model defaults and suggestions, transcription support, deterministic availability, demo configuration and remaining UTC allowance. A missing counter means the full configured allowance remains. This read creates no rows. |
| POST `/v1/copilot/test` | BYOK only. Checks the exact model by GET, then sends a fixed prompt through the chat path with a 128-token output cap. Only a single JSON object `{"ok":true}` passes. No workspace or demo reservation is used. The provider may charge for generation. |
| POST `/v1/copilot/chat` | Accepts 1–12 user or assistant messages of up to 2,000 characters each, ending in a user question. Optional fields include `workspace_id`, `context_id`, `active_view`, `requested_intent`, `thread_context`, `brief_request`, one displayed subject, `provider` and `model`. A mismatched context returns 409 `STALE_CONTEXT`. Refresh before asking again. |
| POST `/v1/copilot/brief/projection` | Supply the server-issued `projection_id` and operation `issue`, `check`, `revoke` or `discard`. See [custom export approval](#custom-brief-previews-and-delivery). |
| POST `/v1/copilot/transcribe` | Accepts `byok` or `demo`, optional `workspace_id` and `screen_context`, and `audio_base64` from 128 bytes through 1.5 MiB decoded. Allowed MIME types are audio/webm, audio/mp4, audio/ogg, audio/wav and audio/mpeg. OpenAI or Gemini receives the recording and a short vocabulary hint including known champion names. The response contains the editable transcript, provider, mode and elapsed server time in `duration_ms`. |

For chat, `auto` selects BYOK when given a key, otherwise the configured demo, then deterministic guidance. Select `deterministic` to keep typed questions on the server without outbound inference. Use `X-Kairon-LLM-Key` over HTTPS only for BYOK. Never put credentials in JSON, URLs or chat. Only `gemini`, `anthropic` and `openai` are accepted. Custom origins and unknown fields return 422. See [operator settings](DEPLOY.md#optional-staff-copilot) before sending team material.

The connection response reports `ok`, `credentials_ok`, `generation_ok`, `latency_ms`, `provider`, `model` (unlisted IDs appear as `custom`), `detail` and nullable `failure_code`. Both `stt_supported` and the compatibility field `supports_stt` describe provider capability. No audio is tested. A provider failure after request validation returns this same result with HTTP 400, 424 or 429. Successful metadata alone leaves `ok` false. The drawer reuses a successful check for two minutes in memory for the same provider, model and key digest. Editing these settings clears it.

Settings reads `suggested_models` and `default_model` from status. The header identifies the BYOK provider, demo allowance or offline mode. Settings shows the exact model ID. It does not identify which attempt answered. With BYOK incomplete, Enter and Send keep the question, announce the setup steps and focus the demo choice when available or the key action otherwise. No message leaves the editor until the coach chooses a usable mode and submits. An unknown saved provider resets the tab preference to automatic selection. After a stale chat request, **Refresh series** loads a new snapshot without resubmitting the draft. Changing provider clears the tab key and resets the model. Custom IDs allow 1–128 ASCII letters, digits, underscores, hyphens and periods. Start with a letter, digit or underscore. Consecutive periods and credential prefixes are rejected. A valid ID still needs model access on the selected account.

**Server Demo AI** uses the shared UTC allowance. BYOK settings link to the selected provider's console. The tab keeps the key and sends it to the server for forwarding on each provider request. The drawer includes up to five earlier turns only within the same actor, workspace, revision, view, subject, mode, provider and model. **Cancel** aborts the client request and restores the question without retrying. The server reserves one unit atomically before outbound work and refunds failures, rejected output, detected disconnects and deterministic recovery. A verified demo answer or completed demo transcript costs one unit including any retry. Delivery is measured at the server response boundary.

`RIFT_DEMO_AI_DAILY_LIMIT` accepts 1–500 delivered requests per team per UTC day. Use 100 for judging week if desired. An absent or empty setting inherits `KAIRON_DEMO_LLM_DAILY_LIMIT` (legacy ceiling 200) or defaults to 25. An invalid override disables demo inference. Chat and transcription use the heavy rate limiter. Each process admits two concurrent provider operations per team or loopback and twelve in total, including connection checks. Saturation returns HTTP 429 `ASSISTANT_BUSY` with `Retry-After: 5` before reserving quota. A timed-out transport occupies its slot until the worker exits.

Voice routing is independent of chat. OpenAI and Gemini BYOK use their own keys. For the two Gemini reasoning presets, transcription uses Flash-Lite on the same key. Custom Gemini IDs retain the selected model. Claude BYOK starts in typing mode. To record, explicitly choose browser dictation or eligible demo voice in Settings. The browser may send audio to its vendor. Demo voice shows the remaining UTC allowance and sends the clip in `demo` mode without a personal key, provider or model override. Each completed demo transcript spends one slot. Mixed credentials return 400.

The service checks decoded length and container signatures before reserving quota or sending audio. Short clips and mismatches return 422 `INVALID_AUDIO`. Header checks cannot establish decodability. An empty transcript, `NO_SPEECH`, a full structured hint and echoes of at least three consecutive vocabulary terms return 422 `NO_SPEECH_DETECTED`. A missing provider candidate is a transport failure. Review the editable transcript before sending. Check the voice destination again after changing provider settings.

**Voice language** in Kairon Agent Settings persists for this staff account and team in the current tab. The menu order is Auto-detect, English (US / Pro LoL), Chinese, Spanish, French, Portuguese, German, Japanese, Vietnamese, Turkish, Korean, Polish and Russian. **Auto-detect** uses the current draft or last question for the existing English or Russian hint, otherwise it sends `auto`. An explicit choice sets `screen_context.language_hint` even on the first turn. Browser dictation uses the corresponding BCP 47 locale or the browser language in automatic mode. Review and edit the transcript before sending. Language selection never submits a question or enables navigation.

**Stop & transcribe** ends capture. **Discard** or closing the pane releases capture resources without submitting a recording to the server. Provider recordings stop at 60 seconds. The client rejects clips under 400 ms or above the encoded request budget (just below 1.5 MiB of audio). Where Web Audio supplies samples, at least two frames must reach 0.003 RMS. This is a low-signal check. The server still checks audio and transcription. The [screen context](../frontend/src/speechContext.ts) supplies spelling hints. It cannot confirm a pick or establish historical availability.

- Optional `screen_context` requires `active_view`. It allows a patch, build, `blue_picks` and `red_picks` (five IDs each), `bans` (ten), `selected_pair` (four including partners), `entities` (twelve) and an optional `language_hint` of `auto`, `en`, `zh`, `es`, `fr`, `pt`, `de`, `ja`, `vi`, `tr`, `ko`, `pl` or `ru`. An omitted or null hint preserves the spoken language automatically. The client defaults to `auto` and includes allowlisted active team names in `entities`. These names never count as selected champions. Forge selections have no assumed map sides. The server resolves names against the local catalog or built-in champion IDs and allows additional public team names only when the active ID and name match the Leaguepedia directory at the series cutoff. Custom team labels alone cannot authorize speech hints. Forge omits series team hints. Only matching series views can supply a workspace-verified patch. The build identifies a cached edition. Demo never derives hints from private starter pools, player labels or notes. For clients omitting the field, BYOK retains its previous champion hints including open starter picks, and demo uses generic vocabulary.
- Gemini receives structured selections, English and Russian terms, up to 45 other champion names and 35 item names. It preserves the spoken language and uses the existing silence sentinel, temperature zero and 1,024 output tokens. OpenAI prioritizes both public team names when present, then includes whole selection terms, macro vocabulary and tricky spellings. The limit is 700 characters and an estimated 180 tokens. The estimate charges every non-ASCII byte and rounds each ASCII word up at three letters per token.
- Explicit [catalog refresh](../backend/rift_oracle/adapters/riot_catalog.py) can fetch the matching item edition with a four-second timeout. Map 11 store, purchase, recipe, price and exception filters select completed items for spelling. Transcription only reads the local cache. An absent table, missing build or empty result uses 35 curated spellings without a migration or CDN request.
- English and Russian draft, lane, macro and composition terms can prompt a targeted clarification about side, wave, level or target. Objective mentions still need applicable timing evidence. A spelling or coaching term supplies no evidence of position, lane priority or a feasible play.

The [transcript normalizer](../frontend/src/lolPhoneticNormalizer.ts) uses the Forge lineup and priority bans, matchup, kit or series picks and bans frozen at capture start. Ambiguous words require a game cue or the relevant displayed champion and phrase. Changed subjects keep the original transcript for review. Dictation appends to typed text. **Auto-run safe navigation** starts off. Only final browser results with confidence at least 0.90, no prior draft, an unchanged subject and an exact, uncorrected local command can open a view, select a Meta role or inspect a uniquely named kit. The exact Russian read-only commands cover Forge, Meta, Matchups, Scouting, Playbook, Clash and Lab. Negation, chained commands and edit requests stay in the editor. Provider transcripts lack that confidence field and always require review. Cancel aborts pending client work. A request already sent may still consume quota.

**Spoken acknowledgments (local device voice)** starts off. The [voice controls](../frontend/src/useVoice.ts) save the preference in this tab's agent settings. They use fixed English or Russian phrases selected from the latest question language. Only a matching voice reporting `localService === true` may speak. With no match, the text status is the only acknowledgment. A navigation acknowledgment requires a matching destination receipt. A preview announcement asks for review. Neither chat text nor task fields supply speech. Stop speaking, start dictation, send a message, change context or audience, turn speech off, close the pane, switch tabs or leave the window to interrupt playback. Dictation has its own separate provider disclosure.

### Displayed subject and command receipts

**Answering about** identifies the confirmed teams, map, turn or stage and revision. Series preparation retains that context until the coach confirms a new series. Editing the chooser never changes the evidence. With no series the drawer asks for a selection before an official draft decision. Chat accepts the full optional `context_ref` alongside `workspace_id` and `context_id`. A mismatch returns 409 `STALE_CONTEXT`. The service rechecks the reference after inference. Changing workspace, turn, revision or Forge branch invalidates pending requests, proposals and voice context. Earlier cards stay marked as superseded.

**Inspect attached context** shows the active selection, exclusions, sample and sharing boundary. Answers retain their original subject badge when the view changes. Read Match as the series patch, Stage sample as the evidence horizon, and Kit build as the cached reference edition. The 27.01 season launch in the explainer is a future example.

A chat turn can carry one of these optional subjects. The server checks workspace access and the immutable revision, resolves champion identities and recomputes available evidence locally. Sending two subjects or injecting evaluated statistics fails request validation. A local selection grants no additional access.

| Field | Selection |
| --- | --- |
| `forge_context` | Optional `branch` (A or B), `branch_revision`, `can_undo` (defaults to false), `cloned_from` (the other branch), `selected_role`, `pool_role`, `sort_by`, `priority_bans` and `evaluation_id` alongside the slots and cohort below. The evaluation ID checks the KB edition SHA-256. A stale edition returns 409. Set `is_empty_branch=true` for an empty board. |
| `matchup_context` | `mode`, `lane`, `champion_id`, `ally_partner_id`, `opponent_id`, `opponent_partner_id`, `league`, `from_patch` and `to_patch`. The order matters. |
| `meta_context` | `role`, `sort_by`, `league`, inclusive patch bounds and `search`. |
| `kit_context` | `champion_id`, `locale` and optional `from_version` and `to_version`. Missing comparisons remain unavailable. |
| `clash_context` | The mounted squad evaluation, stripped of player labels and sync details. |

The drawer freezes the subject when sending. A late answer stays with its original subject and cannot stage edits or trigger navigation. A new subject starts with clean history. The server compares the returned `turn_scope` before carrying earlier hints. Only a matching destination and requested parameters can produce a positive navigation receipt. A failed or superseded request leaves a reason to retry. A separate observer page requires its own checks.

The server derives each navigation label from the validated `view` and checks explicit destinations in the reply. A request to open, switch, filter or compare can trigger a single automatic navigation. A ranking question alone returns evidence. A confirmed navigation receipt appears separately from any offline guidance notice. For automatic view changes the drawer requires both `receipt.applied` and `receipt.actualView === action.view` before reporting success or showing **Evidence checks passed**. A matching receipt for a navigation-only turn follows the destination and offers **Back** for in-workspace navigation. A failed request shows the host reason without a success badge. A switch blocked by unsaved Plan edits shows **Blocked · Unsaved edits** and **Open Plan**. The coach can return to the draft form without discarding changes. Scouting without a series offers **Choose series**. A combined Forge and Top Meta command opens Forge and offers Meta separately. **Undo** on a staging receipt asks Forge to restore the previous branch snapshot while its branch, revision and workspace context still match. Official draft actions remain separate.

The server resolves [custom layouts and recipients](#custom-brief-previews-and-delivery) before team, matchup or navigation lookup. The verifier checks completion claims against the delivered artifact. A proposed command cannot certify a workspace change. Recognized unsupported tier and performance claims are withheld. Named build changes use cached editions. The optional Kit Inspector link opens the comparison on request. Unverified range is labeled **Reach unverified**. Small named samples and sparse ranking leaders show the role, wins, games, smoothed rate, Wilson interval and cutoff. An empty private scrim sample cannot establish a record.

### Follow-up questions and local reads

Before resolving a follow-up or choosing a view, the server checks for unsupported requests. These include unadmitted models and live forecasts, ranked ladder results, missing patch evidence, tournament results and individual player statistics. A compound refusal identifies the unavailable parts and returns `UNAVAILABLE_SCOPE` without calling a provider, substituting stage statistics or automatically opening a view. An explicit empty Meta lookup can offer the broader historical sample with `auto_apply=false`. An own-team sync status question does not request a ladder sample. Ambiguous champion references retain the choices and ask for clarification.

The drawer returns the last `resolved_context` as `thread_context` for the same workspace revision. It displays the resolved champion, lane and opponent. A client can also send prior user turns alone. Only coach messages and validated hints supply referents. Assistant prose cannot establish a fact or supply a champion. Explicit changes take priority. A singular follow-up after a comparison asks the coach to choose. The optional actor scope identifies a session for invalidation and grants no permissions. A different actor scope, workspace or immutable revision invalidates carried hints. Clients sending plain history must keep sessions separate.

[Offline aliases](../backend/rift_oracle/copilot_aliases.py) resolve against current IDs. The table covers the 16.24.1 roster with search spellings and common transliterations. Same-build cached locale manifests can add names. These aliases are independent of the evidence patch and tournament eligibility. Team queries use the directory available at the series cutoff.

- Ability, passive, combo and trade-window questions take precedence over generic timer requests. A plural follow-up can reuse the last unambiguous set in the same conversation and workspace context. Changing the topic or revision expires the reference. Follow-up text cannot establish a cooldown.
- **Analyze Branch A** or **Analyze Branch B** with the displayed pick count uses the visible rehearsal. Optional `forge_context` accepts up to five `ally_slots` and five `enemy_slots` with catalog ID, display name and role, plus optional `candidate_id`, `role`, `league` (default `ALL_TIER1`) and inclusive `from_patch` and `to_patch`. Supply at least one champion unless the branch is explicitly empty. IDs must be distinct, names must agree with the catalog and roles must be unique per side. The server labels this evidence `HYPOTHETICAL_SIMULATION`. It compares opposing slots in the same role and cohort, independently of active series picks. No selection or intent changes. Anonymous hosted chat returns 401.
- The reference block identifies build, locale and freshness. It packs up to 6,144 compact UTF-8 JSON bytes. Forge uses the simulated slots and candidate. Other lookups prioritize explicit mentions, then active picks in assigned role order where known. Unassigned picks retain observed order. `omitted_kits` identifies missing and over-budget records. A full kit supplies attack range, band, movement speed, passive and spell names, Q/W/E/R cooldown and range vectors, and optional descriptive text. The server keeps a complete sanitized sentence of at most 120 characters or omits the text. When full kits exceed the budget, Forge can retain all four cooldown vectors per simulated champion in compact form. A mechanic needs support for that champion and slot. Check rank, haste, reach and cast availability before choosing a trade or waiting.
- The server pairs each requested spell with its owner, attaches base cooldowns and available reach to checked answers, and condenses other cooldowns. A raw range outside the open interval (25, 25000), a malformed vector or a missing value gives **Reach unverified**. Inspect source values separately in the kit card. English descriptions from `en_US` remain labeled in localized replies. Generated prose still passes the full visibility and claim checks. Forge records a comparison status per champion. A missing comparison cannot establish that a champion was unchanged. The server appends exact cached deltas and cooldowns to Forge responses. Change claims need the matching champion and field, supported direction and any quoted values in source order. Mixed rank changes cannot support a uniform increase or decrease. Overall buff and nerf verdicts are withheld. Treat synergy as a hypothesis and cooldowns as unmodified base values.

- An explicit comparison can join two distinct champions with a conjunction in English, Russian or Ukrainian. Explicit opposing sides take precedence. Side packages and duo language cannot establish this shortcut. Matchups preserves order and visible lane and patch filters where applicable. Use **Swap** to inspect the reverse order. Zero games in the selected interval and unavailable data are different outcomes. Widen the filter or inspect kits before selecting a counter. Plain player history returns `UNAVAILABLE_SCOPE`. Unrecognized offline questions request clarification. Timer advice requires a timing or objective question.
- A next-map reserve query uses the confirmed starters. A pick removes the champion for both teams. A ban expires. The ambiguous verb *spend* shows both branches, with remaining options conditional on reaching the next game and on unplayed turns.
- Current staff notes are separate from carried notes. Chat reads up to ten notes through the replay cursor, the active plan and brief status, and a bounded review summary. The replay window comes from TEAM evidence at the current prefix. An unknown deadline stays absent. Recheck prerequisites before acting. Review adaptations still require explicit confirmation.
- Saved blueprint questions read at most eight summaries from the actor's Personal, Team or combined Playbook. A missing list never triggers a save. In Clash, each turn with a nonempty mounted evaluation supplies the squad's format, role pools with tiers, planned bans and simulated opponent bans. The nested contract rejects labels, account identifiers and sync fields. The local evaluator describes remaining picks, collisions and gaps with `estimate: null`.
- Named observer requests set `view=research` and `observer_target` to `timed-replay`, `delayed-analysis` or `retrospective`. The app opens the reserved workspace URL. Playback requires a separate manual action. Leaving the series for an observer discards the drawer session.
- **Generate Role Tasks** considers only role-task proposals. Invalid siblings are omitted with a warning when a valid proposal survives. A general five-role Forge request uses available champions with role evidence subject to series exclusions. The coach decides whether to stage the hypothetical result.
- A combined preparation request offers independent lineup, plan and task proposals in order when feasible. Confirm role assignments and availability, then activate the reviewed plan before saving tasks. Each write requires a current context.

### Custom brief previews and delivery

Send and the Brief starter accept a direction in the final user message. An ordinary five-minute request without `brief_request` keeps the legacy `tactical_brief` response. Opting into `brief_request.template=default_tactical` returns the same staff artifact in `brief_draft.body`. A custom request returns `brief_draft.template=custom` and a null `tactical_brief`. At most one artifact is present. A completion claim needs the matching verified artifact.

The optional [request](../backend/rift_oracle/copilot_models.py) takes `template` (automatic when omitted), `audience` (default `STAFF_DRAFT`), up to five ordered `role_ids`, an optional `format_hint`, `exact_item_count` and `exact_line_count` (1–12 when supplied), and up to 12 plain-text `constraints`. For example, ask for a four-item Jungle and Support checklist through the second Drake, an Early versus Mid table for Branch B, or a three-line `PLAYER_SAFE` card for Bot only. Name the recipients or explicitly include all roles for a player request. Contradictory audiences, recognized unsupported formats, markup and inconsistent dimensions prompt clarification with `UNSUPPORTED_FORMAT`. Invalid typed fields return 422. An empty lineup for a comparison returns `UNAVAILABLE_SCOPE` and asks for picks.

Each custom draft includes a title, audience, roles, format, 1–12 sections, up to four caveats, a nullable `snapshot_ref` and up to 12 citations. Each section has an optional heading and 1–12 blocks. Plain labels allow 80 characters and plain lines allow 180. The whole draft allows 24 blocks including groups, 96 nodes including cells and 32,768 UTF-8 bytes of compact model JSON.

| Block | Content |
| --- | --- |
| `paragraph`, `bullets`, `checklist` | 1–12 lines or items. A checklist declares whether it is ordered. A text node carries a fact, conditional option, coach instruction or label, with optional prerequisites, fallback and up to four references. Facts require a cited reference. |
| `table` | 2–5 columns with 1–10 labeled rows. Each row has one node or explicit `unavailable_reason` per column. A full lineup alone cannot verify a power spike. |
| `group` | A label and 1–4 leaf blocks. Groups cannot contain other groups. |

**Staff composition.** For `STAFF_DRAFT` with BYOK or Server Demo AI, the server sends the last request, layout constraints and server evidence in one turn. The provider can write the reply, title, section headings, groups, lists, tables and explicit gaps in the coach's language. For example, ask for three named sections on engage windows, side-lane setup and cooldowns. A custom table can compare named champions or a displayed Kit, Meta or Matchups selection. A Forge branch stays hypothetical and separate from the active series. Static kits and cached build differences cannot establish live readiness. Confirm wave state, cover, rank, haste and actual timers before choosing to rotate or hold.

The provider returns a single object with `reply` and `brief_draft`. The server binds the audience, roles, template, snapshot, references and mandatory warnings. The parser accepts a complete JSON fence and a leading byte-order mark. It discards model node references and binds fact nodes to the server snapshot. Distinct optional caveats fill only the space left by mandatory warnings within the four-item limit. The remaining draft citations (`source.1`, `source.2`, …) correspond in order to the readable response citations. The final schema limits include all server additions. The server checks explicit structure and counts, each rendered string, cells with their headings and axes, and the complete reading order against the same evidence. Completion language must match the delivered artifact. A preview grants no authority to change a draft, plan or player audience.

English and Russian staff checklists for Jungle and Support through the second Drake must name both owners across the items or headings and include that endpoint. Server warnings distinguish `brief_envelope`, `brief_schema`, `brief_layout`, `brief_node_context`, `brief_join`, `brief_verifier_numeric`, `brief_verifier_scope` and `brief_language` without logging the rejected text. Other prose failures retain their verifier category.

Malformed or unsupported output, conflicting metadata and failed verification discard the entire provider composition. The response uses `BRIEF_UNVERIFIED` with `verifier_rule_family=brief_validation`. A provider outage uses the applicable transport code below. Both return `FALLBACK_DETERMINISTIC` with local safety cues for a supported rehearsal. Offline mode composes locally without inference. Local cues may omit custom headings or columns. The Russian three-item Jungle and Support rehearsal retains priority, vision and the requested second Drake checkpoint. Refresh stale context before retrying.

`PLAYER_SAFE` starts with an isolated selection before inference. A provider may select only `safety` or `tempo`. The server composes and reconstructs the exact player text. The selection contains structured constraints, role-filtered picks and, where available, topic tags from current, issued, matching player-visible tasks. Only an unscoped team selection can include approved win-condition tags. Private names, staff history, raw directives, notes, scouting, corrections, staff-only or revoked tasks and source IDs stay outside that selection. The player draft has no snapshot identifier, citations or node references. The authenticated chat envelope carries context and projection identifiers for coordination only. A new player request must be reviewed separately. A staff draft cannot be relabeled.

**Approval and delivery.** Preview is read-only. A coach can select up to five eligible staff lines of at most 160 characters for unsaved Plan objectives or pre-draft priority. Review any replacement, cancel it or restore previous edits with Discard. Activation, issuing a Dual Brief and sharing remain separate actions.

The [projection endpoint](../backend/rift_oracle/brief_service.py) accepts only the opaque identifier and operation. `issue` approves that exact custom export. `check` returns the approved draft and SHA-256 digest. Staff approval requires a coach or analyst, player approval a coach. Hosted teams also require `EXPORT_STAFF` or `EXPORT_PLAYERS` respectively. An active plan or prior map brief requires a matching active Dual Brief for player delivery. Review and completed maps cannot authorize player delivery. A rehearsal without a workspace can be approved independently.

The browser compares the content and digest before and after encoding for Markdown file, Markdown clipboard, chat copy, printable A4 HTML, PNG, JPEG and Word HTML (`.doc`). A short player card exports only the requested lines. Caveats remain separately visible in the preview. Access loss (403), a changed session or revision, expiry or revocation (409) stops delivery and requires fresh review. `discard` and `revoke` invalidate the preview. A new custom preview supersedes the prior one for the same session and workspace. The process-local cache holds up to 256 entries for 15 minutes. Restart, eviction or routing to another worker requires a fresh preview. Revocation cannot recall previously delivered files or clipboard content.

### Copilot proposals and tactical briefs

`requested_intent` defaults to `auto`. Use `tactical_brief`, `draft_plan`, `role_tasks` or `navigate` to choose a workflow. The drawer sends the edited voice transcript or typed direction when present. Chat reads the authorized series revision, score, picks, bans, earlier Fearless picks, intent, objectives and recent carried notes. A view name is only a hint. An open turn with resolved priority includes the map, format, sides, acting team, action kind, turn number, total open count and up to 20 legal examples. Named champions come first. Recommendation samples then favor available starters and illustrative role options. Stage presence, games and display name break ties. The server checks a proposed step against the full current pool. It withholds wrong-team, wrong-turn, spent, picked and banned choices.

A pick or ban question stays on the current board. Clubs, roles and Fearless constraints provide context. Explicit navigation and spent-list requests remain separate. For an official draft, the server supplies the turn, full legal IDs, prior exclusions and available opponent evidence at the series cutoff. Every named alternative must be available after prior shared picks, current picks and bans. One conditional option is sufficient. Explicit warnings about unavailable champions and grounded historical counts can accompany the advice. An exclusion in one clause cannot authorize a later recommendation. Unsupported options trigger local recovery. A coach must confirm any draft change.

Forge uses only its attached hypothetical branch for turn guidance, including on `draft_plan` requests. It shows the branch and occupied ally slots. The server intersects the available pool with branch constraints, withholding official turn facts and fallback advice. A table requiring a lineup needs staged picks first.

When a public opponent profile matches the series cutoff, the packet distinguishes bans by the team from bans against it. For the active map number, `game_picks` separates overall picks per eligible map from picks when still open at the team's first pick. Unknown opening access stays outside that denominator. A compact ban row needs a single scouting subject. Map, series format, turn, patch, exclusions and open counts need matching evidence. A future conditional reference cannot establish the current game. A lane comparison can describe contingencies without asserting a winner.

With a configured Tier 1 store, even a question without champion names receives up to five leaders per role. A role hint selects up to ten per requested role. Presence counts picks in that role plus bans across roles. Check the sample and patch range before using a leader in a particular matchup. The server includes at most six lane comparisons. Matchups preserves the order of the two sides. The Meta panel and offline reply use the same presence or smoothed rate ordering. A named patch with no games shows a zero count and identifies the broader horizon separately. Ban rate divides bans by all matches in the selected sample. Presence, ban rate and smoothed stage win rate are distinct historical measures. A league qualifier requires that cohort. A single patch requires a populated selection for that patch. In a table the header supplies the metric. A subject heading can govern contiguous metric lines. Each value in a multi-metric sentence needs its own label. Each percentage must match a typed record for the metric and any stated champion, ordered matchup, team and role. An isolated historical metric label can omit the subject only when unambiguous. Exact decimal equivalents are accepted without rounding. Named objective clocks must match the corresponding tactical window across sentence and line breaks. A staff note or replay cursor can supply a separate workspace clock. The same checks apply to nested proposals and brief text. Copilot accepts replies up to 2,000 characters. Stage 6 rephrasing retains its 1,200-character limit.

Role rankings name up to five candidates per role with observed game counts, the requested descriptive metric and the applicable horizon. For an unqualified ranking, the server attaches the scoped shortlist to verified coaching prose. An incorrect number still disqualifies the provider reply.

The [fact registry](../backend/rift_oracle/copilot_language.py) checks replies, proposal prose, brief bullets and deterministic prose outside the typed catalog renderer. Localized names and inflections resolve against the supplied identities. The request and verifier share the same rules for ordering sides. “Against B, A” and a postposition attached to B both use A's record against B. Ambiguous directed filters return `422 INVALID_SCHEMA`.

- **Stage evidence.** `smoothed_stage_wr_pct`, `presence_pct` and `ban_rate_pct` identify distinct metrics. A continuation can reuse a subject when the label, qualifiers and sample agree. The verifier accepts localized units, decimal commas and either placement of the percent sign. The game count and rate must agree on one ordered row, including both partners in a duo. A cohort header can give the total separately. Keep the full interval in `meta.scope_label` or its local equivalent. “From patch 26.01 to latest in this edition” cannot support a rate “on 26.01” or “(26.01)”.
- **Kit evidence.** Each number needs its champion, stat or slot and, for one cooldown from a vector, the correct rank. Digits in resolved names and exact Data Dragon build citations cannot authorize other numbers. The verifier checks recognized mechanics against the owning ability's retained summary and requires a local qualification for conditional mechanics and trade windows. Summary prose, prior turns and notes cannot supply numeric evidence. These checks cover specific language patterns and cannot establish the truth of arbitrary prose.

Scouting resolves the series opponent and named teams, with at most two summaries. An explicit lookup miss opens the team picker with the requested name and no substituted profile. Each reports its source, cutoff, eligible maps, patches, frequent bans by and against the team and up to two leaders per role. The series cutoff, strict 24-hour embargo and active patch reset apply. A local GRID archive is excluded from Copilot. Stage aggregates use their own historical horizon. Inspect the cited horizon before applying it to a current patch.

The [transport](../backend/rift_oracle/copilot_models.py) adds `proposed_actions` (empty by default, maximum four) and nullable `tactical_brief`. For ordinary chat the system message is static. The last user turn carries untrusted JSON inside `<VERIFIED_WORKSPACE_DATA>` tags. Its `facts` list contains typed rows with snapshot-local IDs and server-rendered snippets. Staff notes have no authority to add facts. Private scrim summaries and previous-map picks are local reads.

Providers return one JSON object with 1–8 `segments` containing short `text` and up to six `fact_ids` per segment, `candidate_ids` for draft options, at most three proposals and an optional brief. Legacy `reply` remains supported. The server inserts exact records, omits invalid segments and verifies the assembled response again. When no structured segment survives and at least eight seconds remain, the server can request one repair under the same deadline. Pick and ban advice requires legal candidate IDs. The coach confirms every change. Offline recovery uses the requested evidence, including ordered matchups with Wilson intervals, scouting denominators, Fearless exclusions, static kits and patch clocks. No provider receives command authority. Fenced JSON is accepted. Verified prose remains usable and can be supplemented locally for a requested workflow. The [service](../backend/rift_oracle/copilot_service.py) checks nested text and identifiers, resolves names locally and drops invalid proposals individually. An unsupported reply or invalid requested brief triggers offline recovery. Provider prose follows the latest message language, defaulting to English. JSON keys, enum values and identifiers stay stable. A single nonempty bullet can stand for a list. The tactical template accepts a 4–120 character title, a 4–220 character directive, 1–4 draft bullets and 1–3 bullets per remaining group. Bullets have a 160-character limit. Up to four caveats can each use all 180 characters. Out-of-bounds provider content fails validation without truncation. The latest question can supply a repeated integer such as a level. The five-minute brief label supplies its duration. Neither supplies independent match evidence or authorizes probabilities, hidden locations or command claims. Language filters cannot establish the truth of free text. Review the advice and its sources before acting. Offline guidance uses multilingual routing hints. Russian summaries and offline brief language notices accompany English templates. Verify the underlying source and match build before acting.

| Proposal | Workspace behavior |
| --- | --- |
| `navigate_ui` | Only this proposal accepts `auto_apply` (default false). The first automatic request per answer attempts to open a view once. Lab and Research open Research. Scrims and Signals open Signals. In Forge, **Back to previous filters** restores the pool selection, search, sort and scroll without using rehearsal Undo. Map Log stays separate from timed Replay. Server-resolved `kit_champion_id`, `kit_compare_from` and `kit_compare_to` open the Kit Inspector. A unique authorized Cloud9 vs FlyQuest practice Game 2 can supply `series_target` and `series_revision`. No series is created or reset. The drawer stays open for in-app views. Select **Show again** to repeat it. Filters include `role_filter`, `champion_search`, `sort_by`, `patch_filter` and `opponent_filter` where supported. Meta sorts by presence or smoothed win rate. Matchups preserves `matchup_mode`, `matchup_lane`, `champion_search`, `opponent_champion`, `ally_partner_champion`, `opponent_partner_champion`, `league_filter`, `from_patch` and `to_patch`. A single patch can also use `patch_filter`. Saves to Playbook, Map Log notes, replay starts and Clash sync remain manual. |
| `propose_forge_lineup` | Preview a whole change. Optional `target_branch`, `base_revision` and `operation` (default `stage`, also `copy_to_branch`, `replace`, `remove`, `undo`) identify the destination and edit. `copy_after_stage` copies the staged board for comparison. Conflicts reject the change as a unit. Each branch retains up to 50 prior edits in memory. Only a branch reporting `can_undo=true` receives an Undo proposal. A newly cloned branch can identify its source without inventing a prior edit. Undo restores both sides, exclusions, bans and selection with a new revision. Up to five distinct `priority_bans` appear beside the lineup and in Forge after explicit handoff. They do not ban a champion. Spent picks and bans invalidate a lineup. With priority bans, every slot must be available in the series. A catalog-only preview can reference another edition, but the drawer blocks unavailable handoffs. Role placements remain provisional and Forge rechecks restrictions. |
| `propose_draft_undo` | The server identifies the last confirmed turn and draft version. Dismiss leaves the draft untouched. The coach confirms the existing official undo command separately. |
| `propose_draft_step` | A coach confirms one ban or pick through the existing draft action command. Opponent logging is labeled separately. A conflicting request prepares a conditional response or explains the wait. Fearless exclusions list previous locked picks by game and team. Draft lock is separate. |
| `propose_plan_draft` | Select one to five map objectives. Clear **Include objective, win condition & fallback** to keep the other fields. Before the first turn the selected lines share the 400-character map priority limit. Later, **Load into Plan** prepares unsaved map edits. Confirm replacement of existing edits or keep them. **Discard draft and restore edits** restores the previous fields. Check the draft and any pool conflict before activation. Only coach activation saves a new plan revision. Loading edits leaves an issued brief unchanged. |
| `propose_role_tasks` | **Open Plan to activate** opens the review screen when needed. Each included row starts at `STAFF_ONLY`. Edit trigger and fallback (4–180 characters each), reset a row, exclude it or explicitly choose `PLAYER_VISIBLE`. Inspect the counts before confirming. One coach-only `POST /v1/workspaces/{workspace_id}/maps/{map_no}/tasks/batch` commits the selected one to five tasks against the current active plan and context. A retry of the same selection uses the same command key. Changing the selection or edits creates a new key. A change to a player-visible task revokes the active brief. Staff-only changes leave that brief intact, even if a legacy client sends `revoke_active_brief=true`. |

The standard workflows work offline without a key. A response lineup needs observed role or player-pool support. Its sources identify the basis and the later-map cost of a Fearless pick. Unsupported slots stay open for manual rehearsal. Chat cannot lock a draft, accept a recommendation, issue a Dual Brief, activate intent or record execution. The drawer displays up to six turns in the current session. Earlier answers retain their original sources. A revision change disables stale commands. Clear the conversation or sign out to remove earlier answers.

The brief separates the coach directive, draft plan, early, mid and late decisions, vision and river control, macro and micro cues, and limits. Eligible public KB counts are descriptive. Cached Data Dragon kit values, build differences and tactical windows are static references. Confirm the tournament realm, cooldowns, visible waves and objective timers before committing. Missing samples remain unknown. Copy Markdown or export a local 2× PNG, JPEG or escaped Word HTML `.doc` for staff review. These files can contain private coach notes and have no player-safe issuance or revocation guarantee. Use the separate Dual Brief flow to prepare an approved player copy.

Read `mode_used`, `context_id`, `citations`, `grounding_status`, `fallback_reason` and `demo_remaining_today` with the reply. `VERIFIED` indicates the applicable output checks passed. It provides no forecast admission or guarantee of factual accuracy. Unsupported claims and provider unavailability yield `FALLBACK_DETERMINISTIC` in chat. The service withholds unsupported probabilities, scrim claims, hidden positions and activation claims. `MODEL_NOT_ADMITTED` remains in force.

Two optional, nullable response fields identify fallback causes without exposing rejected text, prompts or credentials. Older responses can omit both fields.

| Field | Allowed values |
|---|---|
| `fallback_code` | `REPLY_TOO_LONG`, `REPLY_UNVERIFIED`, `BRIEF_UNVERIFIED`, `TURN_CONFLICT`, `DEMO_UNAVAILABLE`, `UNAVAILABLE_SCOPE`, `UNSUPPORTED_FORMAT`, `INVALID_PROPOSAL`, `CLARIFICATION` or a transport fallback below |
| `verifier_rule_family` | `numeric_binding`, `mechanic_support`, `scope_or_horizon`, `vision_or_perspective`, `forecast_or_execution`, `forbidden_or_format`, `brief_validation` |

Transport fallbacks are `PROVIDER_OVERLOADED`, `PROVIDER_TIMEOUT`, `PROVIDER_NETWORK_ERROR`, `PROVIDER_RESPONSE_TOO_LARGE`, `PROVIDER_EMPTY_RESPONSE`, `PROVIDER_SAFETY_BLOCKED`, `PROVIDER_REDACTED` and residual `PROVIDER_UNAVAILABLE`. These return HTTP 424 on direct checks or transcription. Chat discards failed output and can offer separately labeled deterministic guidance. A rejected key, unknown model or unsupported request returns 400 with `PROVIDER_AUTH_FAILED`, `INVALID_MODEL` or `PROVIDER_BAD_REQUEST`. Provider throttling and demo exhaustion return 429 with `PROVIDER_RATE_LIMITED` or `DEMO_QUOTA_EXCEEDED`. Gemini invalid-key responses with upstream status 400 map to `PROVIDER_AUTH_FAILED`. The composer retains the question and offers **Use Deterministic Offline** for provider errors. An expired staff session still requires sign-in. See [operator limits](DEPLOY.md#optional-staff-copilot) for retry eligibility.

Narrow uncertainty statements can pass without rate evidence. They cannot authorize a separate numeric claim, unsupported mechanic or unconditional lane advantage. The service records bounded failure stages for transport, envelope, language, evidence checks, staff structure, node context and joined claims. Diagnostics exclude prompt and provider content, credentials, custom model IDs and personal identifiers.

### Issued Dual Brief

At issue time the server snapshots `series_intent` separately. For an activated `HUMAN` plan with objectives, the first objective is the approved `win_condition`. Remaining objectives stay with staff. Other plans and empty objective lists use series intent as the condition. Staff exports label both fields. Earlier snapshots without `series_intent` display their stored `win_condition` as intent and remain unchanged.

Player Markdown, print HTML and chat use the allowlisted condition. Additional objectives, staff tasks, assumptions, constraints and scouting notes stay private. PNG, JPEG and Word HTML use the issued Markdown for the selected audience. Reloading or revising a plan cannot replace the saved condition. Issue a new brief to share a revision.

## Series backups

A coach with both `draft.lock` and `workspace.create` can use these routes within the owning team. POST bodies use `WorkspaceCommand` with the workspace ID, expected state version, context reference and a fresh idempotency key. Reuse the same body for a retry after a lost response.

| Method and path | Effect |
| --- | --- |
| POST `/v1/workspaces/{workspace_id}/clear` | Returns 201 and the new workspace snapshot. Locks the saved original against edits, creates an empty series, and records both changes in one transaction. |
| GET `/v1/series-backups?offset=0` | Lists up to 20 team entries plus `has_more`. Each entry identifies a frozen backup, a new series, or a restored original. |
| POST `/v1/workspaces/{workspace_id}/restore` | With the frozen workspace's current version, returns 200 and the editable original. The newer workspace remains separate. |

A frozen snapshot contains `series.backup.saved_at` and `successor_id`. An unlocked original adds `restored_at`. A successor points back through `series.reset_from`. A stale version, a stale reference, a write against a frozen series or restoration of a live series returns 409 with a fresh command key. Reload the current snapshot before deciding whether to retry.

A manual reset preserves teams, staff side, rules, format, patch, the earliest configured side and first-pick selection and the champion catalog. The new draft starts at 0–0 without prior picks, bans or Fearless exclusions. Rosters, completed maps, approvals, tasks, notes and issued briefs stay with the original. Clearing does not revoke a brief. A restored original becomes editable, and a subsequent clear protects its latest saved position. The team history uses the same PostgreSQL database and cannot recover unsaved local input or replace disaster recovery.

## Saved series and staff-attested starts

GET `/v1/saved-series` requires authenticated `workspace.read`. Only the active team's workspaces are visible. Loopback reads only unowned workspaces. Guests receive 401. Supply `offset` (default 0, nonnegative), `limit` (1–50, default 20), optional literal case-insensitive team or label substring `q` and `origin` (`ALL`, `MANUAL`, `PRACTICE` or `SYNTHETIC`). The manual filter excludes the practice preset. Filtering precedes pagination. Latest ledger time and workspace ID sort descending. The extra row determines `has_more`.

Each of the returned `entries` has only `workspace_id`, `label`, `origin`, `fixture_id`, `is_practice`, `game_no`, `max_games`, `stage`, `score`, `patch_id`, `state_version`, UTC `saved_at` and `restored`. Restored originals return to the list. Frozen backups stay in **Series backups**. **Open saved series** reloads and verifies the selected ID, editable state and exact revision before switching. Agent resume uses the same authorized selection. Zero or multiple matches yield `UNAVAILABLE_SCOPE` and a request to choose in Series preparation. Neither read creates a series.

POST `/v1/workspaces` with `origin=MANUAL` accepts optional `ManualSeriesSetup.prior_maps`. Omit it for a fresh start. Each consecutive `game_no` from 1 needs a participant `winner_team_id`, five `home_picks` and five `away_picks`. Optional `blue_team_id` stays unknown if absent. Every pick must be canonical, in the series pool and unique across both teams and every prior map. Reject a clinched score or history beyond the format. The score follows the winners. The next game starts with independent side and first pick, no turns or bans, and all ten picks per prior map excluded for both teams.

Prior records carry `history_basis=STAFF_ATTESTED`. Their confirmation time records entry by staff. Ban lists, pick order, game telemetry and historical review snapshots remain unknown. Staff may register 5–15 players and five starters before the first action of the starting map. Conditional projections show reachable maps and remaining champions under assumed picks. Role feasibility, observed execution and win probabilities remain separate. A custom team has an independent opaque ID even if its name matches a team in the archive.

## Manual practice and correction

GET `/v1/practice-series` requires an authenticated staff principal with `workspace.read`. Hosted and shared accounts need an active team and see only that team's workspaces. Local loopback reads only unowned workspaces. Guest access is denied. The read returns `PracticeSeriesListResponse` with up to 20 `entries` for `practice-cloud9-g2`, excluding any workspace with a `series_backup` record. Restored originals remain accessible through Series backups. Results sort by latest ledger timestamp, then workspace ID, both descending.

Each entry contains only `workspace_id`, `label`, `game_no`, `stage`, `score`, `patch_id`, `state_version` and `saved_at` (UTC time of the latest recorded revision). No staff notes, roster, draft actions or private manual series appear. The staff chooser now uses the broader saved-series read. **Start Game 2 practice** remains a separate creation command.

An opt-in POST `/v1/workspaces` with `origin=MANUAL`, `fixture_id=practice-cloud9-g2` and the Cloud9/FlyQuest BO5 setup runs a scripted opening draft, staff note and game result. It requires create and draft-lock permissions. The second map remains uncommitted. Its result is unknown. For this preset, an initial roster may also be registered before the first action of Game 2. This leaves the opening game unchanged.

The following POST routes use the existing `DraftLockRequest` envelope with workspace and draft versions, context reference and idempotency key. All require coach draft authority and workspace access.

| Route under /v1/drafts/{draft_id} | Result |
| --- | --- |
| preview-practice | Computes a deterministic legal continuation of the unfinished manual draft in memory. Returns a PracticePreview extending DraftView with per-team role assignments and a preview_hash. No command or new workspace is persisted. |
| apply-practice | Also requires creation authority. PracticeCopyRequest adds an optional preview_hash. The browser sends it. A mismatch returns 409 STALE_CONTEXT. Revalidates under the source row lock and creates a separate workspace owned by the same team. Returns a WorkspaceSnapshot with series.practice_source_id. A retry with the same key returns the original creation receipt. Source versions and actions stay unchanged. |
| undo | Removes the last action of an unlocked manual draft and increments both versions. Previous ledger snapshots remain intact. |
| reset | POST /v1/drafts/{draft_id}/reset atomically clears all current turns and increments both versions once. Earlier maps, Fearless exclusions and ledger snapshots stay intact. Empty, locked or synthetic drafts return 400 ILLEGAL_ACTION. Stale versions return 409 VERSION_CONFLICT. |

Role assignment matches five distinct picks per team. Earlier picks, the current prefix, submitted roles and exclusions constrain the allocation. Confirmed staff player pools have precedence. Only eligible Leaguepedia role observations for the exact team, patch and cutoff can contribute counts. Counts are historical team role picks among resolved observations. Example roles are editable assumptions. UNVERIFIED slots remain open for coaching purposes and carry a placeholder only to compute a complete legal projection. The simulation allocates the staff side first, then the opponent. Bans use remaining observed team bans and rotating role examples. An available practice reserve is illustrative and requires review.

Draft Forge checks ally and manual opponent slots against the current server pool when a workspace is bound through either the pool or scouting frame. A spent, already picked, banned or out-of-pool slot returns 422 INVALID_SCHEMA. The historical matchup view remains accessible without adding any unavailable slot to the active tree.

The detached draft keeps the position, roster, map history and notes. Plans, approval history, linked assumptions and publication state remain in the source. Practice does not imply legal tournament conditions, viable roles or a validated win forecast.

For a released Leaguepedia cohort, game-number summaries may include `opening_access` and `recall`. Opening access checks bans and earlier opposing picks before the team's first pick under an assumed global prior-pick lockout. Missing or conflicting histories are unknown. Recall compares the latest eligible complete draft with frequent picks from strictly earlier releases in other series. The full profile still includes the latest draft. No calibrated performance or historical service availability is claimed.

The optional observer session has its own typed routes, admission gate and file-order cutoffs. [Local retrospective API](SOURCE_BACKED_COACHING.md)

## Local transport

The backend listens on loopback. All API requests use JSON. For POST, PUT and PATCH under `/v1/`, the server stops reading at the first chunk that exceeds the route limit (131,072 bytes by default, 589,824 for `/v1/scrims/import-csv` and 2,101,248 for the base64 envelope on `/v1/copilot/transcribe`) and returns `422 INVALID_SCHEMA` with `Cache-Control: no-store`. `POST /v1/workspaces` accepts `{"schema_version":"1.0","idempotency_key":"<client UUID>"}` and creates a workspace with the fixed local coach actor. `GET /v1/workspaces/{id}/snapshot` returns the current state. `GET /v1/demo/fixture` returns public synthetic catalog metadata only, never undisclosed future events or outcomes.

Every successful mutation returns the complete workspace snapshot. Every state-changing request after creation includes `schema_version`, `workspace_id`, `context_ref`, `expected_state_version`, and `idempotency_key`. The server resolves actor and permission; the client cannot supply them.

```json
{
  "schema_version": "1.0",
  "workspace_id": "workspace-id",
  "context_ref": {"immutable_context_id": "context-id", "context_hash": "sha256:..."},
  "expected_state_version": 0,
  "idempotency_key": "client-uuid"
}
```

## Snapshot shape

The response contains:

- `schema_version`, `workspace_id`, `synthetic: true`, `stage`: `DRAFT | PLAN | REPLAY | REVIEW | COMPLETE`.
- `context`: canonical DecisionContext; `context_ref`: its immutable reference.
- `series`: `{series_id, label, game_no, wins_required, teams:[{team_id,name,score}], completed_maps:[...]}`. Only confirmed maps enter this list.
- `ruleset`: `{ruleset_id,label,provenance,history_pick_restriction,history_ban_restriction}`.
- `draft`: `{draft_id,draft_version,locked,complete,actions:[{action_id,kind,acting_team_id,champion_id}],next_action:{kind,acting_team_id}|null,pool:[{champion_id,name,available,reasons:[string]}],picks:{team_id:[champion_id]},bans:[champion_id]}`. The pool always has the whole fictional catalog, including unavailable reasons.
- `plan`: `{plan_id,plan_version,lifecycle,title,series_intent,map_objectives,change_reason,originating_context_ref,activation}` or null. A plan proposal appears after draft lock and after a map transition. Activation is permitted after the next draft is locked.
- `replay`: `{session_id,cursor_game_ms,max_game_ms,checkpoints:[{game_ms,label}],revealed_events:[{event_id,game_ms,available_game_ms,label}],facts:{mid_priority:{value,missing_reason},river_vision:{value,missing_reason},objective_spawned:{value,missing_reason}},outcome_available:boolean,outcome_preview}` or null. Public checkpoints identify disclosure times, not future outcomes.
- `recommendations`: entries with `{recommendation_id,opportunity_id,revision,kind,goal,lifecycle,action_basis,action_text,reason_codes,withdrawal_reason,coach_response,latest_response_id,execution_status,context_ref,earliest_game_ms,latest_game_ms}`. `execution_status` remains `UNKNOWN` without separate evidence.
- `model_result`: `{status:"NO_RECOMMENDATION",estimate:null,reason_codes:["MODEL_NOT_VALIDATED"],message}`.
- `review`: `{map_id,game_no,winner_team_id,summary,accepted_options,observed_executions,lessons:[string]}` or null.
- `notice`: plain-language synthetic scope.
- `staff_action_history`: the [staff receipts](#staff-action-and-correction-history) visible to the requesting principal.

### Staff action and correction history

**Plan** and **Review** show a collapsed chronological list for coaches and analysts in the owning workspace. The [store](../backend/rift_oracle/store.py) checks team ownership before reading current state or a saved review. A viewer gets no entries. The player allowlists exclude the list, including from custom inference, previews and delivery. The existing Dual Brief approval footer still identifies the issuer.

The workspace JSON keeps the latest 200 receipts in command order. Each write uses the same transaction as its underlying decision. Older workspaces start empty without a migration or inferred backfill. A practice copy starts a separate history. Saved reviews retain the cutoff of the original review. The existing database ledger and backup retention still apply. The limit bounds the live list, not the lifetime of the original ledger.

Each entry identifies its action, kind, decision state, map, actor, UTC recording time, revision and context hash. The revision refers to the draft turn version, plan version, brief version or workspace state version for tasks, results and observations. The context hash identifies the checked command cutoff. Reversals reference the original turn, revocations reference the issue, result corrections reference the first result, and observations reference the recommendation. A retained `parent_action_id` links to `#staff-action-<id>` in Plan and Review. Following it scrolls and focuses the original entry without issuing a command. Parent IDs remain visible even when the parent falls outside the retained list. Corrections append a new receipt. Simulation, unsaved edits, free-text reasons, task prose, chat and audio have no place in the receipt summary.

## Commands

| Route | Additional request fields | Behavior |
|---|---|---|
| POST /v1/drafts/{draft_id}/actions | `expected_draft_version`, `action:{kind,acting_team_id,champion_id}` | Validate and append one pick/ban atomically |
| POST /v1/drafts/{draft_id}/lock | `expected_draft_version` | Lock complete draft and create/refine proposed plan |
| POST /v1/plans/{plan_id}/activate | `expected_plan_version`, `selected_revision`, `originating_context_hash` | Explicit coach activation. Optional `edits` at draft lock follow [PlanRevision](API_CONTRACTS.md#7-planrevision). Synthetic replay starts at 00:00. |
| POST /v1/replay/sessions/{session_id}/commands | `command:"step"|"seek"|"reset"`, `cursor_game_ms` only for seek | Advance to next checkpoint or seek; backward seek/reset changes generation, branch stays stable |
| POST /v1/recommendations/{recommendation_id}/responses | `response`, nullable `expected_response_id` | Compare the prior decision ID and append the new response atomically |
| POST /v1/maps/{map_id}/review | none | Confirm disclosed fixture outcome; freeze review and update series score once |
| GET /v1/workspaces/{workspace_id}/reviews/{map_id} | none | Read the original successful map review receipt for this workspace and map |
| POST /v1/workspaces/{workspace_id}/next-map | optional `reserve_pick` | After review, start next draft with eligible pick history and proposed next plan; terminal series rejects transition |

The response value is `ACKNOWLEDGED`, `ACCEPTED`, `DEFERRED` or `REJECTED`. A new opportunity initially has a null `latest_response_id`. Send that value as `expected_response_id` (omission also means first decision). Each saved decision has a new ID. To revise it, send the latest ID from the snapshot with a new key. A stale ID returns `409 VERSION_CONFLICT` and preserves both decision and ledger. An exact retry returns its original receipt, including receipts created before the ID field existed. A coach response preserves the game state version and immutable context. Acceptance alone leaves execution unknown.

**Record observed execution** is a separate coach confirmation in controlled replay. The same responses route also accepts an `ExecutionObservationRequest` with `source=COACH_REPLAY_OBSERVATION`, `observed_action_id`, `game_ms` and the accepted `expected_response_id` in the workspace command envelope. Omit `response` for this command. The server checks the candidate, map, replay generation, current cursor, context, response and open window. An exact retry returns its receipt. A second observation for the opportunity conflicts. The resulting `COACH_OBSERVED` status describes the coach's attestation in the rehearsal. Review counts distinct observed opportunities in that generation and leaves missing evidence null. Rewinding preserves the historical receipt and starts a fresh generation. No telemetry match or causal outcome is implied.

The first fixture uses 20 draft actions (ten picks, ten bans) and a fictional champion universe. Both teams' prior confirmed picks become unavailable; prior bans do not carry forward. The second fixture map ends the best-of-three rehearsal at two wins for the same fictional team.

Plan versions are independent of map numbers. Map 1 uses proposal version 1. The between-map proposal is version 2; locking the next draft archives that proposal and creates version 3 with a new origin context. Activation never rewrites an earlier proposal under the same version.

## Coach-authored series planning

Create a synthetic series from the preparation screen. The original fixture is the default. The scenario selector also offers BO3 A–C and BO5 A–F. To reproduce a full series, choose scenario A for its format. Select **Assess a series plan** before the first draft action. Enter the objective, win condition, priority, fallback and pick order. The offline example uses C07 as the required pick, C21 as the flexible pick and the river preparation window. Compare the branches, inspect the draft and later pools, choose **Lock all 20 actions**, then **Activate plan**. The marked option depends on the selected pick, the patch and the currently disclosed vision and mid-priority conditions.

- Workspace creation accepts an optional `fixture_id` such as `rehearsal-bo5-a`. Old workspaces resolve to the original fixture. The series projection identifies the configured maximum games, win target and remaining reachable game numbers. The fixture's private winner sequence stays behind the disclosure clock.
- `POST /v1/workspaces/{id}/assessment` uses the usual command envelope. `operation: ASSESS` takes the coach's `intent`. It creates a proposed version and compares two complete drafts from the same empty draft checkpoint. `operation: SELECT` takes `branch_id` of `primary` or `substitute`. The server validates and locks the selected draft in one transaction. Before selection, `operation: MANUAL_DRAFT` retains the submitted intent and releases individual picks and bans. All three operations use the workspace version, immutable context and idempotency checks.
- In `series_projection`, each hypothetical draft has its own simulated score and pick history. Its reachable-score conditions and both teams' pools are inspectable. `later_map_meta` separately counts reached fictional sample games with known pick records for a particular patch, ruleset, format, map number and starting score. It reports distinct reached, known, available and picked counts. Role fit and a win estimate remain unknown.
- A successful map review confirms the result, picks, score, cutoff and next-map pool in the same transaction. The receipt exposes that pool in `review.next_pool` for manual and assessed drafts. The list is empty once the series closes. At the win target the series enters terminal review. Otherwise, `revision_comparison` shows the proposed changes, their evidence and the resulting next pool. A later coach edit has its own attribution. `active_series_plan` retains the previous activation through draft selection. The new map uses its revision only after an explicit activation against the current context. The receipt for an identical retry preserves its original result.

The creation screen retains the pending request body and key in the tab until it receives the workspace ID. A retry after a lost response replays that body. Explicitly starting a different creation allocates a fresh key.

In the synthetic river window, `latest_game_ms` is the readiness deadline of 650,000 ms. `latest_start_game_ms` is 590,000 ms after subtracting the 60,000 ms lead time. The server admits an action at the exact last start with both prerequisites present. Each subsequent observation retains its own immutable context. A continuous action opportunity retains its ID and coach response across observations in the same map, plan version and generation. An interrupted prerequisite or rewind requires a fresh decision. Review counts the final acceptance once per opportunity in the confirmed generation.

At 20:00 the replay has no result preview. At 20:01 the disclosed completion event supplies the winner, map, disclosure time, current score and projected score. Only the review write changes confirmed history. Series review reads that stored receipt when the coach inspects an earlier map from the current draft.

The between-map comparison records the spent pick and its evidence separately from an available reserve candidate. Pool order supplies an unranked placeholder. The coach can choose or confirm a distinct available reserve when preparing the map. The resulting map plan starts as a proposal.

[Series and assessment fixtures](../fixtures/synthetic/README.md) · [HTTP workflow tests](../tests/backend/test_series_cycle.py)

### First Selection rehearsal

Choose **First Selection · Red picks first** to play a BO3 in which Ember opens on Red. Confirm map one and advance to see Aurora open on Red. Each draft rail shows the stable team, map side and pick priority. Confirmed picks remain attached to the selecting team and excluded for both teams under global Fearless. **First Selection · Draft priority unknown** lets the coach inspect the eligible pool while draft commands and plan comparison wait for an assigned actor.

Choose **First Selection · Map sides unknown** to rehearse the converse. Ember holds first pick and draft actions can proceed. The assessment withholds side-specific scouting until the map sides are known.

Workspace creation accepts `rehearsal-first-selection-bo3`, `rehearsal-first-selection-unresolved` and `rehearsal-first-selection-unknown-side`. The server returns the selection in `draft.selection` and records it with each confirmed map. Branch continuations carry their assumed selection, ruleset and assessment cutoff. The original profiles retain their fixed order. Existing idempotent responses retain their original payload. [HTTP acceptance cases](../tests/backend/test_first_selection.py)

## Conflicts and retained evidence

Errors follow `{error:{code,message,request_id,context_ref,recovery_hint,retryable}}`. Expected version and context mismatches return 409. Identical idempotency key/body returns its original response; conflicting reuse returns `IDEMPOTENCY_CONFLICT`. The key scope is local actor, operation, workspace, and key. A replay rewind never removes prior decision records. Undisclosed outcomes are not exposed in a snapshot.

PostgreSQL stores workspace state, immutable contexts, exact idempotent responses, and an append-only command snapshot ledger. Successful mutations lock the workspace row and commit all affected records together. The development profile retains these records without automatic expiry. A read or draft validation never advances the authoritative state.

The current replay projection contains only recommendations from the current execution generation whose creation cursor has been reached. A rewind retains older recommendations and responses in the audit store, while removing them from the current as-known-then projection. Review metrics count the current generation; a prior rehearsal's acceptance does not become current-pass execution or acceptance. Immutable context detail reads are explicit audit access, not implicit replay seeks.

Request JSON rejects duplicate keys, non-finite numbers, unknown fields, and boolean values where integer versions are required. The fixed local actor is guarded by loopback peer/host and origin checks. This is a local development profile, not shared authentication.

## Verification

Run `.venv/bin/python -m pytest tests/backend -q` from the repository after installing the pinned development dependencies. The suite starts real PostgreSQL using the local runtime helper and covers the connected two-map loop, draft races, idempotency, human plan activation, unavailable outcomes, rewind isolation, immutable contexts, review provenance, source manifest checkpoints, and an actual database process restart.

The canonical HTTP models live in `backend/rift_oracle/http_models.py`; generated TypeScript and JSON schemas are produced by the shared contract workflow. Full canonical recommendation records remain attached to their typed UI projections.

## Implementation boundary

The executable contract source and tests determine implementation coverage. The full specification also includes arbitrary sources, role constraints, source corrections, branch forks, asynchronous inference, and shared authorization; these are not implied by this slice.

## Local static reference catalog

In **Draft workspace → Preparation catalog → Patch 26.23 · Syndra E**, a coach can inspect Riot's verified base cooldowns and test the consequence for a fictional second cast. The read-only `GET /v1/catalog/patch-evidence` accepts the `PatchQuery` context. Reported tournament applicability requires independent assignment evidence. Public lookups neither ingest data nor change a workspace. [Sources and reproducible lookup](PATCH_CROSSWALK.md)

`GET /v1/catalog/champions` reads the cached current build. Historical reads require `scope=historical` and an admitted Data Dragon patch or pinned version. `GET /v1/catalog/images/{version}/{locale}/{filename}` serves an immutable verified PNG or a 404. All catalog metadata responses and errors carry `Cache-Control: no-store`. Successful versioned portraits carry `private, max-age=31536000, immutable`. These routes read the local cache. Only the explicit refresh CLI makes public network requests. [Catalog operation](VISUAL_FIRST_CANDIDATE.md)

### Champion kits, build comparisons and tactical clocks

Select one or both 1v1 portraits in Matchups to compare abilities and cooldowns. Each selected ID loads once per mounted comparison. A swap reuses the two columns. Build, locale and identity must agree. Retry a failed side independently. The comparison reads the previous kit edition when the selected kit loads. A cached roster alone cannot supply a comparison. Forge shares one on-demand **Kit** inspector across candidates and filled slots. Escape returns focus to its trigger.

In a non-synthetic draft, select a candidate from the pool or Preparation catalog and open **Kit & cooldowns** below Draft rules and history. The card reads on demand and pins its comparison to the returned build. A coach can check whether a planned trade assumes the right range or cooldown before confirming a choice. This reference never changes availability, validates tournament rules, predicts a matchup or activates a plan.

| Read-only request | Selection and response |
|---|---|
| `GET /v1/catalog/champions/{champion_id}/kit` | Defaults to `scope=current` and `locale=en_US`. Use `scope=historical` with Data Dragon `patch=16.23` or `version=16.23.1`. An exact Riot ID wins, followed by a unique case-insensitive ID or display name match. For example, Wukong resolves to `MonkeyKing`. A ready result includes the build, catalog freshness, check time, stats, passive, ordered Q/W/E/R, rank strings and range profile. A missing build, old cache or unknown champion returns HTTP 200 with `kit_unavailable` and a null kit. |
| `GET /v1/catalog/images/spells/{version}/{filename}` | Resolves a published passive or spell by exact case-sensitive basename. A verified 64 × 64 PNG returns `image/png`, `X-Content-Type-Options: nosniff` and `Cache-Control: public, max-age=31536000, immutable`. Missing, corrupt or invalid images return 404 without immutable caching. |
| `GET /v1/catalog/patch-diff` | Compares the newest two kit editions for `locale` in numeric order. Pin `to_version` to use its cached predecessor or supply `from_version` to choose the earlier build. Optionally filter by `champion_id`. Only shared ID/key pairs are compared. Changes include the field, before and after values and one of `STAT`, `SPELL_COOLDOWN`, `SPELL_COST` or `SPELL_RANGE`. A ready empty list means no tracked changes. Missing builds return `insufficient_editions` with the cached versions. Missing filtered identities return `champion_unavailable`. Unreadable comparisons return `unavailable`. |
| `GET /v1/catalog/tactical-ruleset` | Returns the versioned [Summoner's Rift reference](../backend/rift_oracle/tactical_ruleset.py), planning windows, four phase anchors and a tournament verification note. Optional `patch` selects the curated clocks. From 25.09, Grubs spawn at 08:00, Herald at 15:00 and Baron at 20:00. From 26.1, first Scuttle is 02:55. First Drake is 05:00. The second Drake at 10:00 is the earliest rehearsal case. In play, add five minutes to the confirmed kill. Check the actual realm. Without a recognized patch the response retains general regime notes. |

Invalid selectors, inconsistent patch and version pairs and reversed or identical explicit builds return 422. These routes use local reference data, set no cookies and perform no writes. They require hosted authentication unless guest preparation is enabled. No champion or match selection leaves the service.

The current card is a base-game reference independent of the workspace patch, historical matchup cohort, ability haste, items and live cast state. The bands use base attack range below 300, from 300 through 524 and at least 525. Data Dragon rank strings are displayed as supplied. Cached builds can skip releases. The comparison omits other mechanics and cannot establish the direction of a balance change or a win-rate effect.

The passive and each spell expose a nullable `image_url`. The server joins local image references when reading the kit. A legacy cache returns null without migration. The card preserves the slot letter when the URL is absent or the image fails. Browsers request only local paths.

Refresh the two editions explicitly, using the desired historical Data Dragon patch in the first command.

```sh
uv run python scripts/refresh_riot_catalog.py --patch 16.23 --require-kits
uv run python scripts/refresh_riot_catalog.py --require-kits
```

The [refresh command](../scripts/refresh_riot_catalog.py) reports `validated_kits` and `cached_ability_slots` for the selected edition. The default refresh uses the exact `image.full` names from the full document. An image manifest must cover P/Q/W/E/R for every champion. Partial manifests, invalid PNGs and different bytes for one build and basename fail publication. Use `--skip-icons` to keep existing images and skip icon downloads. The 8 MiB full document must agree with the summary roster. The summary, portraits, kits and any new ability images publish atomically. Without `--require-kits`, an unavailable full file permits summary and portrait publication. Malformed data fails the refresh. Existing pinned kits cannot be replaced. A failed refresh retains the prior selection and marks it stale.

The curated timing reference distinguishes older examples from changes in Riot's [25.09 notes](https://www.leagueoflegends.com/en-gb/news/game-updates/patch-25-09-notes/) for Voidgrubs and Herald and [26.1 notes](https://www.leagueoflegends.com/en-us/news/game-updates/patch-26-1-notes/) for the earlier start, Scuttle, Homeguard, plating and Baron. Wave, level and setup windows are planning cues. Check the realm, actual wave state and objective timers before using them. [Offline regression cases](../tests/backend/test_wf171_champion_kits_and_tactical_ruleset.py)

## Timed archive observer

`POST /v1/retrospective/replay` accepts `source` of `SYNTHETIC` or `HISTORICAL`. It creates the local active session at cursor zero. Historical mode requires source-enabled admission. `GET /v1/retrospective/replay/{session}` returns the confirmed cursor, playback status, speed, source identity, perspective and latest admissible frame. `POST` to the same session accepts one `command` of `play`, `pause`, `speed_1` or `speed_2`. The `replay_warnings` array retains unsupported reversal diagnostics. While downstream state is invalidated the frame is null and playback can advance to a full snapshot. EOF and ERROR are terminal. Superseded session IDs return 409. All responses use no-store. [Playback and disclosure](SOURCE_BACKED_COACHING.md#timed-local-playback)

## Stage 2 opponent scouting and plan-assumption attachment

Receipt-bearing derived scouting stores require schema version `2.1`. Rebuild older caches from the authorized inputs. No rebuild changes decision ledgers. For dated queries, the directory, profile, draft range and role priors require release strictly before the 24-hour embargo cutoff and receipt at or before the requested instant. Leaguepedia rows without a receipt are excluded. SQLite stores and compares normalized UTC times as `YYYY-MM-DDTHH:MM:SS.ffffffZ` per map. Legacy observer data without receipt fields retains its release-only limitation.

For Leaguepedia blind labels the store reconstructs each prefix from maps released at least 24 hours earlier and received by the target map's batch. The directory, profile and Draft Range still enforce the caller's receipt and release cutoffs. Opposing unknowns or a flex that can cover the role leave a pick unclassified unless a resolved opponent already occupies it. The denominator is blind plus response. Series adaptation reports paired series, champions tested, open denominators and unknowns by game, Game 1 and Game 3+ Wilson intervals, and observed picks following opponent bans. Complete drafts define team ban shares.

Leaguepedia sync resolves pick and ban aliases against each historical catalog before counting or assigning roles. Unresolved rows contribute to `UNRESOLVED_CHAMPION_ALIAS`. The seconds and minutes fields retain their declared units and `MM:SS` uses a seconds component below 60.

Read-only loopback endpoints serve point-in-time opponent scouting profiles from a local precomputed SQLite store (`LOCAL_GRID_ARCHIVE` or `LEAGUEPEDIA_ARCHIVE`, opened read-only via `file:...?mode=ro` with `PRAGMA query_only = ON` when `--scouting-db` or `RIFT_SCOUTING_DB_PATH` is supplied) or the self-contained offline fixture (`SYNTHETIC_FIXTURE`, default for portable/CI/judge runs). `LEAGUEPEDIA_ARCHIVE` contains public pro-draft history only; game number comes from the source `GameId` suffix. Its per-game aggregates include complete drafts for Games 1–5 across separate series, not a within-series trend or win forecast. Leaguepedia does not expose publication timestamps, so the maturity proxy starts at game end and a row is additionally withheld until its first local receipt is at or before the requested `as_of`. Pick roles are the ones recorded by Leaguepedia editors and are kept only when a team's five picks cover all five roles. Objectives, gold deltas, live state, and spatial/vision evidence are not inferred from that source and remain unknown. All `/v1/scouting/*` responses and errors carry `Cache-Control: no-store`, remain loopback-only, and enforce `model_admission: "MODEL_NOT_ADMITTED"`.

- `GET /v1/scouting/teams` (optional `?as_of=...`) returns available teams, map/series counts, observed patch list, release date bounds, `default_as_of`, and explicit `source_mode` / `synthetic` provenance. When `as_of` is supplied, counts, patches, and release bounds filter strictly to `released_at + 24h < as_of` so post-cutoff series are never disclosed. Bare `YYYY-MM-DD` cutoffs are interpreted conservatively as `T00:00:00Z`.
- `GET /v1/scouting/profile?team_id=...&as_of=...&patch=...` enforces strict `AS_KNOWN_THEN` filtering (`released_at + 24h < as_of`) and returns role pools, objective and spatial evidence where the source supports them, bounded episode references, exclusions, and `SPARSE_SUPPORT` warnings when eligible team-maps `< 5`. `series_adaptation` always presents Games 1–5 separately with complete-draft map counts, pick/ban action counts, and the most frequent picks/bans with denominators. Champion shares are the fraction of maps containing the champion. A `SERIES_ADAPTATION` finding appears only when a champion is left for Games 2–5 more often than map order explains: an exact test within the same series, corrected for every champion checked, at 5%. Any attached finding stays a coach-authored assumption, not an activated recommendation. Missing observations remain `null` or explicitly unavailable, never coerced to zero.
- `POST /v1/workspaces/{id}/assessment` also accepts `operation: "ATTACH_SCOUTING"` with a dated `scouting_finding` (`finding_id`, `team_id`, `team_name`, `as_of`, `cutoff`, `axis`, `evidence_basis`, `visibility`, `source_mode`, `summary`, `target_assumption`, `decision_effect: "CONFIRMS" | "CHALLENGES" | "REOPENS"`, `denominator`), as well as optional `attached_scouting_findings` on `operation: "ASSESS"`. Attached findings persist on `WorkspaceSnapshot.attached_scouting_findings` and flow into proposed plan assumptions and evidence IDs without ever auto-activating a plan. Attaching findings is permitted in `DRAFT` and `PLAN` stages only and returns `422 ILLEGAL_ACTION` once a map enters `REPLAY`, `REVIEW`, or `COMPLETE`. [Scouting tests](../tests/backend/test_scouting_profile.py)

`scripts/sync_all_data.py --once` is an explicit CLI operation, never an HTTP side effect. It writes local databases and caches outside Git, starts the first Leaguepedia request at January 1 UTC by default, then refreshes with a 14-day overlap and at least a two-second request interval. Leaguepedia (`CC BY-SA 3.0`) and public Data Dragon require no API key. Oracle's Elixir is local CSV input only (`NON_COMMERCIAL_RESEARCH_ONLY`); Riot SoloQ is optional and requires a local roster plus `RIFT_RIOT_API_KEY`. A clean clone remains offline on `SYNTHETIC_FIXTURE`. See the root README for judge setup and local launch commands.

### Game 1 ban comparison

Draft and the staff Agent share Leaguepedia `access_findings["1:ban:<champion>"]` for the Game 1 pick leaders. The opening question ranks observed picks when open at the first team pick by count. A complete draft with an opposing ban is compared with drafts where neither side banned that champion. Self-bans enter neither group. The summary compares up to three reported top-lane picks by count in the ban group against the same champions in the other group. A top pick must follow the ban. The finding denominator counts both groups' eligible top picks.

Game 2 W–L appears in the evidence. It uses an independent denominator of unique, later, valid results for the same team, opponent, series and session. Missing results remain unknown. Patches, opponents and sides can differ across groups. No win-rate effect is estimated. Both groups need at least five top observations and five matched results each, plus five open drafts and three observed picks for the champion, to surface a conditional option. These are descriptive support thresholds. Only the staff team's opening ban turn with a matching patch in the sample and an available champion can show that option. The global Fearless rule carries picks forward for both teams. A ban applies to one map.

The four English staff questions cover the opener, top alternatives, next-map eligibility and outcomes. They use the series history cutoff even during Game 2 practice. The server resolves them locally before consulting a provider or substituting the practice map's confirmed picks. They create no draft actions or plan changes. Compare branches opens the existing coach assessment.

## Stage 3 shadow draft-range (M02_L2_cond), 5! flex & dual pool_basis

Read-only loopback `GET /v1/workspaces/{workspace_id}/draft-range` (`Cache-Control: no-store`, query param `top_k` in `1..10` defaulting to `5`) scores the current draft turn's server-validated legal champion pool `C_i` using a pure-Python stdlib (`math`) implementation of the 10-feature conditional multinomial logit `M02_L2_cond` (`backend/rift_oracle/draft_range.py`, zero `numpy`/`scipy`/`catboost` runtime dependency) plus exact `5!` flex role assignment (`backend/rift_oracle/adapters/grid/roles.py:resolve_flex`).

- **Two runtime data modes:** `SYNTHETIC_FIXTURE` (default for portable/CI/judge runs; deterministic self-contained 10-weight profile and fictional legal pool) and `LOCAL_GRID_ARCHIVE` (explicit `--m02-frozen-dir` / `RIFT_M02_FROZEN_DIR` loading frozen starter `kr-grid-02-frozen/` weights verified against `checksums.json` alongside `+24 h` embargoed counts from read-only `scouting_stage02.sqlite`). Synthetic workspaces always evaluate and report `SYNTHETIC_FIXTURE` (`synthetic: true`) even when the service is configured with `LOCAL_GRID_ARCHIVE`, and zero-support `LOCAL_GRID_ARCHIVE` queries surface an explicit `ZERO_ARCHIVE_SUPPORT_UNIFORM_FALLBACK` limitation.
- **Dual `pool_basis` provenance & status:** `GET /v1/workspaces/{workspace_id}/draft-range`, `WorkspaceSnapshot.series_projection`, and `WorkspaceSnapshot.assessment` propagate explicit `pool_basis` (`OFFICIAL_VERIFIED` vs `PATCH_POOL_MINUS_FEARLESS`) and `pool_basis_caveats` (`["DISABLEMENTS_UNVERIFIED"]` whenever official tournament disablements are not verified). Status distinguishes `ACTIVE_TURN`, `EMPTY_LEGAL_POOL`, `PRIORITY_UNRESOLVED`, and `DRAFT_COMPLETE`. Probabilities strictly normalize over legal `C_i` (`|sum(p) - 1.0| <= 1e-12`, zero mass on banned, picked, or Fearless-carried-over champions, clamped to `[0, 1]` after assertion) and emit explicit `other_mass = 1 - sum(top_k)` and `other_count`.
- **Governance & coach authority:** Every response carries `model_id: "M02_L2_cond"`, `serving_admission: "MODEL_NOT_ADMITTED"`, `shadow_status: "OFFLINE_PROSPECTIVE_CANDIDATE_PENDING_G0_G8"`, per-team `5!` flex marginals (`status: "RESOLVED" | "FLEX_AMBIGUOUS" | "UNKNOWN"`, `entropy_bits`, `unassigned_mass`), and an explicit `m01_map_win` abstention block (`status: "ABSTAIN"`, `serving_admission: "MODEL_NOT_ADMITTED"`, `reason_code: "KR_GRID_03_AWAITING_SEALED_HOLDOUT"`, `estimate: null`). Clicking a candidate in Draft Workspace only populates Candidate preview; nothing auto-picks or auto-locks.
- **Archival legacy scorer:** `backend/rift_oracle/stage01_model.py` (`Stage01Scorer`, `kr-grid-01-v1`) is marked `ARCHIVAL_SUPERSEDED` while keeping `/v1/retrospective/map-strength` backward-compatible for `scripts/check_stage01_integration.py`; active Stage 2–3 coaching flows never consume `kr-grid-01-v1`. [Stage 3 draft-range tests](../tests/backend/test_draft_range_stage03.py)

## Stage 4 shared browser workspace (opt-in staff auth, team/role isolation & URL sync)

The default local runtime preserves `LOCAL_LOOPBACK` single-user behavior (`actor_id="local-coach"`, `role="COACH"`, `team_id=null`) with zero login friction or breaking changes to loopback tooling. Opt-in `SHARED_STAFF` mode is enabled via `create_app(..., staff_auth=...)`, `scripts/dev.py --shared-auth-config <path>`, or `RIFT_SHARED_AUTH_JSON` (fail-closed `ValueError` on duplicate, weak `<16`-char, or empty tokens). Non-loopback `--host` bindings require shared authentication; `RIFT_ALLOWED_HOSTS` and `RIFT_ALLOWED_ORIGINS` enforce an explicit allowlist (wildcard `*` rejected).

- **Authentication & session endpoints (`Cache-Control: no-store`):**
  - `GET /v1/auth/me` returns `AuthStatusResponse` (`auth_mode`, `authenticated`, `principal`, `allowed_operations`, `public_free_tier_enabled`).
  - `POST /v1/auth/session` exchanges a staff access token (`Authorization: Bearer` or JSON `token`) validated via constant-time SHA-256 `secrets.compare_digest` for an HMAC-SHA256 signed `HttpOnly`, `SameSite=Lax` cookie (`kairon_staff_session`). Tokens are never echoed in responses, logs, or browser storage.
  - `POST /v1/auth/logout` clears the session cookie (`Max-Age=0`).
  - All `/v1/*` routes emit `Cache-Control: no-store` except successful `200` immutable versioned portraits and ability icons under `/v1/catalog/images/*`.
- **Team isolation & server-authoritative role checks:** Workspaces created in `SHARED_STAFF` mode bind `rift_workspaces.owner_team_id = principal.team_id`, and `rift_decision_ledger` records `actor_id` and `actor_role`.
  - Unauthenticated calls to workspace or scouting routes return `401 UNAUTHENTICATED`.
  - Cross-team access on any workspace-scoped route returns `403 FORBIDDEN_TEAM` without disclosing target team state.
  - **`COACH`:** all reads and all mutations.
  - **`ANALYST`:** all reads plus team-scoped `POST /v1/workspaces`, `POST /v1/drafts/validate`, and `POST /v1/workspaces/{id}/assessment` (`ASSESS` / `ATTACH_SCOUTING`). Blocked (`403 FORBIDDEN_ROLE`) on `draft.action`, `draft.undo`, `draft.reset`, `draft.lock`, `plan.activate`, `replay.command`, `coach.response`, `map.review`, `series.next_map`, and `SELECT_BRANCH`.
  - **`VIEWER`:** reads only; all mutations return `403 FORBIDDEN_ROLE`.
- **Per-actor idempotency, URL sync & concurrency (`PA36`, `PA39`):** Idempotency namespaces key on `(actor_id, operation, workspace_id, idempotency_key)` so concurrent staff never collide on keys, while optimistic concurrency (`expected_state_version` + `context_ref`) returns `409 VERSION_CONFLICT` / `STALE_CONTEXT` on racing writes. The React client syncs `?workspace=<id>`, polls snapshots every 3 s while visible in `SHARED_STAFF` mode, refreshes on `online` / `visibilitychange`, surfaces non-destructive `409` recovery, and disables Coach-only controls with `"Coach authority required"` hints for `ANALYST`/`VIEWER`. [Stage 4 backend tests](../tests/backend/test_stage04_shared_workspace.py) · [Concurrency harness](../scripts/check_stage04_concurrency.py) · [3-context UI check](../scripts/check_stage04_shared_ui.mjs)

## Public competitive free tier and Clash preparation

`RIFT_PUBLIC_FREE_TIER` defaults to false. The server accepts `1`, `true` or `yes` case-insensitively. An explicit `create_app(public_free_tier=...)` overrides the environment. The demo Compose overlay defaults to true. Set the flag to `0` for invite-only hosting. Transport checks, rate limits, the optional demo gate and read-only restrictions still apply before guest access. Local loopback keeps its existing coach identity.

When authentication is required and enabled guest access is reported by `GET /v1/auth/me`, a visitor without a session gets no principal or staff operations. The following table lists every additional guest route. Existing session and demo bootstrap endpoints keep their own checks.

| Method | Paths |
|---|---|
| GET | `/v1/catalog/champions`, `/v1/catalog/images/{version}/{locale}/{filename}`, `/v1/catalog/images/spells/{version}/{filename}`, `/v1/catalog/patch-evidence` |
| GET | `/v1/catalog/champions/{champion_id}/kit`, `/v1/catalog/patch-diff`, `/v1/catalog/tactical-ruleset` |
| GET | `/v1/kb/status`, `/v1/kb/champions`, `/v1/kb/champions/{champion_id}/relations`, `/v1/kb/matchups`, `/v1/patch-regimes` |
| GET | `/v1/clash/riot-sync/status` |
| POST | `/v1/draft-forge/evaluate`, `/v1/clash/pool-evaluate` |

Anonymous Forge accepts manual preparation only. Workspace pools, scouting mode, workspace or scouting team IDs and stale editor identity headers return `401 UNAUTHENTICATED`. The service skips comfort overrides. Private resources still require authentication. Hosted guest preparation performs no PostgreSQL writes and reads no workspace or team content. Hosted release readiness and session validation still apply. Sign-in, private route denials and authenticated team operations retain hosted auditing.

Supply each KB and patch filter once. Public matchup reads exclude SoloQ. Because provider contributions cannot be separated after aggregation, each immutable public KB generation must contain only Leaguepedia stage matches tagged `CC_BY_SA_3_0` and no restricted stage quarantines. The public reader rejects a mixed or restricted generation with `503 SOURCE_UNAVAILABLE` even for a narrower league filter. Use the synthetic marker only for wholly fictional verification bundles. The existing staff path retains its access checks.

### POST /v1/clash/pool-evaluate

This stateless request is allowed in read-only demo mode and counts against `RATE_LIMIT_HEAVY_RPM`. See the [version 1.0 models](../backend/rift_oracle/clash_models.py) and [evaluator](../backend/rift_oracle/clash_prep.py). A captain can start with one role and inspect which additional picks to rehearse.

```json
{
  "format": "CLASH_3_STANDARD",
  "roster": [
    {"role": "TOP", "champions": [
      {"champion_id": "Ornn", "tier": "SIGNATURE"},
      {"champion_id": "Gnar"}
    ]}
  ],
  "enemy_target_bans": ["Ornn"]
}
```

- Supply one to five distinct roles with up to 12 distinct IDs each. Optional team and player labels allow 80 and 64 characters. The UI keeps labels in the browser. League defaults to `ALL_TIER1`. The optional patch bounds use the same inclusive horizon and reset floor as PA42.
- All five rows return, including empty roles. Signature and comfort picks count toward depth, in that order with ties in input order. Practicing picks count separately. Zero or one ready pick is a critical gap. Below the target the role is ban vulnerable. Both Standard formats require three ready picks and `AMATEUR_BO3_FEARLESS` requires five. These are rehearsal thresholds. They cannot certify availability over a series.
- Up to five explicit enemy targets test the original pools. With no targets, remove each role's first two ready picks in separate scenarios. In the example, Top is ban vulnerable with Gnar remaining. Up to ten planned squad bans exclude primary and backup choices. Shared picks flag the roles that would lack depth if denied. The evaluator can move a flex pick to fill another role with no alternative.
- The response includes survivors, the distinct primary lineup, the Forge structural passport, five player briefs and a checklist. Role-specific stage games, shrunk win rate, 95% Wilson interval and presence are descriptive. Without a configured KB, use local catalog IDs or the synthetic fixture, surface unresolved IDs and missing profiles, and omit stage rates. Manual counts remain the captain's declarations. `predictive_model_status` is `MODEL_NOT_ADMITTED` and `estimate` is null.

For anonymous free-tier requests, `GET /v1/auth/me` can include `flyquest_jayce`, a fixed Game 2 aggregate frozen at startup from the public Leaguepedia archive. Without a matching sample the preview gives no counts. This grants no access to team profiles or workspaces.

For `AMATEUR_BO3_FEARLESS`, `maps_covered` counts fully matched five-role lineups after planned bans, up to three maps with no champion reuse. READY requires the existing role depth plus 15 distinct picks. Standard modes check one lineup. Enemy picks may still deny those options.

The guest shell opens Clash by default and supports `?view=clash|forge|meta|matchups`. Other views offer team sign-in without loading private data. Use `?signin=1` to enter the staff flow directly. Squad edits persist under `kairon-rift.clash-prep.v1` on the browser profile across sign-out. Use Reset before handing over a shared device. A captain chooses whether to open a full lineup in Forge, copy the brief or print it. None of these actions activates a plan. Riot observations stay in memory and outside the saved browser draft.

### Own-team Riot links

[Transport models](../backend/rift_oracle/clash_sync_models.py) and [service](../backend/rift_oracle/clash_sync.py) implement a separate, optional team cache. Sync is off by default. Never send a credential from the browser. The hosted demo cannot enable sync through an environment override. See the [review packet](RIOT_PRODUCTION_APPLICATION_PACKET.md).

| Request | Access and result |
|---|---|
| `GET /v1/clash/riot-sync/status` | Capability only. Anonymous for the free tier. Disabled or unconfigured returns `RIOT_KEY_PENDING_PRODUCTION`. |
| `GET /v1/clash/riot-links` | Team members including viewers see unexpired links, display IDs, timestamps and sanitized summaries. |
| `POST /v1/clash/riot-links/sync` | Coach or analyst. Require role, platform, game_name, tag_line, consent_scope `OWN_TEAM_PREP` and boolean consent_confirmed (also accepted as player_consent_confirmed). False returns 400 INVALID_SCHEMA. Disabled returns 503 RIOT_SYNC_UNAVAILABLE. |
| `DELETE /v1/clash/riot-links/{link_id}` or `DELETE /v1/clash/riot-links` | Coach or analyst. Delete one or all team links and return deleted_count and deleted_at_utc even when refresh is off. A foreign or missing link removes zero rows. |

The team comes from the session, or `local` for loopback. Auth modes are isolated. One link per player and role within a team. Unlink before replacing either. The server serializes team writes, enforces a ten-minute cooldown across actors and reserves force_refresh for loopback. Provider rate limits return 429 and Retry-After. A failed sync retains prior unexpired evidence. Each snapshot expires 30 days after sync. Reads prune expired rows and a background sweep runs once a minute. No PUUID or hash is exposed.

The adapter samples at most 20 unique matches by interleaving three recent lists, up to ten each from queues 420, 440 and 700. It checks timestamps against the sync cutoff and resolves numeric IDs against the local catalog. Limited or missing coverage cannot establish a player's complete history. Mastery and all-role play are descriptive. Manual tiers take priority in the 12 slots per role. Imported picks can be hidden for this session. Fictional sample squads remain separate.

## Stage 5 real-telemetry plan monitor, 10 s / 2 s spatial windows & review-to-next-draft loop

Stage 5 connects `MacroExtractor` (`backend/rift_oracle/adapters/grid/macro_extract.py`) directly into replay monitoring and between-map review (`PA37`, `PA38`, `ADR-012`), supporting both the deterministic offline `SYNTHETIC_FIXTURE` stream (default) and optional pinned `LOCAL_GRID_ARCHIVE` `.jsonl.zst` files (`scripts/dev.py --source-root <path>` / `RIFT_MONITOR_SOURCE_ROOT`, strictly prefix-bounded, zero raw archive/team/player IDs exposed). All endpoints enforce Stage 4 `SHARED_STAFF` auth (`401 UNAUTHENTICATED`, `403 FORBIDDEN_TEAM`, `403 FORBIDDEN_ROLE`) and `Cache-Control: no-store`, while preserving `LOCAL_LOOPBACK` backward compatibility.

- **`GET /v1/workspaces/{workspace_id}/monitor`** (optional `?as_of_seconds=<int>&include_correction=<bool>&perspective_kind=OBSERVER|TEAM`):
  - Returns a 10 s downsampled overview timeline (`frame_slice(..., step_seconds=10)`), the active `MacroTimingWindow` (`NOT_STARTED | OPEN | CLOSED | INVALIDATED | UNKNOWN`) with `earliest_game_ms`, `latest_feasible_start_ms`, `ready_deadline_ms`, `changed_prerequisite`, `consequence`, and `fallback`, plus prerequisite evaluations with strict provenance (`OBSERVER_SPATIAL_PROXY` + `TEAM_VISION_UNKNOWN` for river/pit proximity, `Control Ward` purchases, and `-r` ultimate cast proxies; `OBSERVED_OBJECTIVE` for direct Void Grub / Drake kills and timers).
  - Enforces strict honesty contracts: missing ward-placement evidence yields `status: "UNKNOWN"` (`reason_code: "TEAM_VISION_UNKNOWN"`) and is never marked satisfied; `scrim_admission_status: "SCRIM_FEED_NOT_PROVISIONED"`; `m08_dynamic_win: { status: "ABSTAIN", estimate: null, serving_admission: "MODEL_NOT_ADMITTED", reason_code: "M08_MODEL_NOT_ADMITTED" }`.
  - Records immutable episode marks (`AS_KNOWN_THEN`) binding `plan_id`, `plan_version`, `game_clock_seconds`, `source_cursor`, and `original_evidence`; when a late reversal/correction arrives after the original cutoff, `original_evidence` remains verbatim and the update is attached separately under `later_correction`.
  - Enforces `PA37` perspective isolation via `filter_for_perspective`: under `perspective_kind=TEAM`, observer-only enemy coordinates, enemy ward purchases, enemy ultimate casts, and unseen NPC timers are stripped and listed under `redacted_observer_fields` (`OBSERVER_ONLY_REDACTED`) so observer-only information never leaks into `TEAM` advice or exports.
- **`GET /v1/workspaces/{workspace_id}/monitor/window-detail`** (`?start_seconds=<int>&end_seconds=<int>&perspective_kind=OBSERVER|TEAM`):
  - Loads on-demand 2 s positional/NPC detail frames (`frame_slice(..., step_seconds=2)`) bounded strictly to `end_seconds - start_seconds <= 120` (wider spans return `422 WINDOW_SPAN_TOO_LARGE`), keeping default monitoring lightweight while preserving fine-grained spatial inspection around active objective windows.
- **`POST /v1/workspaces/{workspace_id}/review/adapt`** (`COACH` or `ANALYST`; `VIEWER` blocked with `403 FORBIDDEN_ROLE`; permitted only during `REVIEW` stage):
  - Links a specific monitor `mark_id` and `alternative_id` to a proposed next-map plan revision (`status: "PROPOSED"`) and structured `plan_diff` (before/after objective focus, prerequisite threshold, and fallback).
  - **Never auto-activates:** explicit `POST /v1/plans/{plan_id}/activate` by `COACH` is required during `REVIEW` (activating the revised plan in place without advancing stage); once activated, `POST /v1/workspaces/{workspace_id}/next-map` carries the activated revision into Map 2 Draft as `WorkspaceSnapshot.carried_adaptation` (unactivated proposals are dropped), syncing to authorized team staff in `SHARED_STAFF` mode (`PA38`). [Stage 5 backend tests](../tests/backend/test_stage05_plan_monitor.py) · [Stage 5 UI check](../scripts/check_stage05_monitor_ui.mjs)

## Stage 6 grounded strategic agent (deterministic Q&A, claim verification & prompt-injection resistance)

Stage 6 connects Stages 2–5 (`ScoutingService`, `DraftRangeService`, `PlanMonitorService`, `assessment`, `series_projection`, and `domain`) into one strictly read-only, deterministic Q&A and explanation service (`backend/rift_oracle/strategic_agent_models.py`, `backend/rift_oracle/strategic_agent.py`; `STRATEGIC_AGENT.md` §1–§14, `AG01–AG19`, `ADR-012`, `PA20`, `PA24–PA27`) with zero external LLM network calls or new runtime dependencies.

- **`POST /v1/workspaces/{workspace_id}/agent/ask`** (`workspace.read` — authorized `COACH`, `ANALYST`, and `VIEWER` in `SHARED_STAFF` mode; `401 UNAUTHENTICATED` without auth, `403 FORBIDDEN_TEAM` across teams; `Cache-Control: no-store`; zero state mutation):
  - Accepts `AgentAskRequest` (`schema_version: "1.0"`, `question` `1..500` chars, `expected_state_version`, `context_ref`, optional `focus: "AUTO" | "DRAFT_BRANCH" | "TIMING_WINDOW" | "SCOUTING" | "REVIEW_ADAPTATION"`, optional `as_of_seconds`, optional `include_correction`, optional `perspective`).
  - **Strict context & generation binding (`AG01`, `AG04`):** verifies `expected_state_version` and `context_ref` (`immutable_context_id` + `context_hash`, which includes replay `generation_id`). Any mismatch returns `409 STALE_CONTEXT` (or structured `ABSTAIN_STALE_CONTEXT` via the service helper `allow_stale_abstain=True`) rather than answering from superseded state.
  - **Deterministic routing & grounded evidence assembly:** routes questions without following instructions embedded in question or evidence text (`AG10`) across four evidence domains (`DRAFT_BRANCH`, `TIMING_WINDOW`, `SCOUTING`, `REVIEW_ADAPTATION`) and explicit refusal intents (`UNSUPPORTED_FORECAST`, `UNSUPPORTED_ACTION`, `PROMPT_INJECTION`). Returns `AgentAnswerResponse` with plain coach summary, 6 structured sections (`what_changed`, `plan_impact`, `available_option`, `condition_or_deadline`, `alternative`, `unknowns_and_limitations`), `citations` (`source_module`, `evidence_basis`, `pool_basis`, `visibility_basis`, `as_of`, `immutable_values`), `evidence_ids`, `pool_basis` + `pool_basis_caveats`, `serving_admission: "MODEL_NOT_ADMITTED"`, `verification`, `coach_authority_notice`, `abstain_reason_codes`, and `limitations`.
  - **Honest abstentions & `PA37` perspective isolation:** requests for win-rate percentages or victory guarantees abstain with `MODEL_NOT_ADMITTED` and `CAUSAL_CLAIM_PROHIBITED`; enemy ward-placement / fog-of-war questions abstain (`ABSTAIN_MISSING_EVIDENCE`, `TEAM_VISION_UNKNOWN`); official tournament disablement guarantees abstain (`DISABLEMENTS_UNVERIFIED`); embedded mutation/prompt-injection instructions abstain (`PROMPT_INJECTION_IGNORED`, `COACH_AUTHORITY_REQUIRED`) with zero state mutation. Under `perspective.kind = "TEAM"`, timing-window citations and prose strictly exclude observer-only enemy coordinates, enemy ward purchases, enemy ultimate casts, and unseen NPC timers (`OBSERVER_ONLY_REDACTED`).
  - **Computation vs. language separation (`AG09`, `AG18`, `PA20`):** defaults to `UnavailableRephraser` (`language_mode: "DETERMINISTIC_TEMPLATE"`). An injected `LanguageRephraser` may propose rephrased prose, which must pass deterministic `verify_candidate_prose` (`ClaimVerifier`) checking numeric grounding (`UNGROUNDED_NUMBER`), spatial-proxy honesty (`PROVENANCE_VIOLATION_SPATIAL_PROXY`), pool-basis honesty (`PROVENANCE_VIOLATION_POOL_BASIS`), causal/guarantee & unadmitted-model prohibition (`PROHIBITED_CAUSAL_OR_GUARANTEE_CLAIM`, `UNADMITTED_MODEL_CLAIM`), team/side consistency (`TEAM_SIDE_MISMATCH`), `TEAM` redaction integrity (`PERSPECTIVE_REDACTION_VIOLATION`), and coach authority (`UNAUTHORIZED_ACTIVATION_CLAIM`). Any rephraser error or verifier rejection logs reason codes and falls back cleanly to the deterministic template (`language_mode: "DETERMINISTIC_FALLBACK"`, `fallback_used: true`). [Stage 6 backend tests](../tests/backend/test_stage06_strategic_agent.py) · [Stage 6 UI check](../scripts/check_stage06_agent_ui.mjs)

## Stage 7 autonomous ops health, patch refresh, gated registry & paired H06 kit

Stage 7 adds persistent SQLite-backed operational intake, versioned patch analysis, a `G0–G8` gated model registry (`backend/rift_oracle/ops_models.py`, `backend/rift_oracle/ops_runner.py`, `scripts/ops_daemon.py`), clean-host operator setup & recovery documentation ([OPERATOR_GUIDE](OPERATOR_GUIDE.md)), and the pre-registered paired `H06` decision-evaluation kit ([H06_EVALUATION_PROTOCOL](H06_EVALUATION_PROTOCOL.md), `backend/rift_oracle/h06_cases.py`, `scripts/check_stage07_h06_harness.py`) with zero new runtime dependencies.

- **`GET /v1/ops/health`** (`response_model=OpsHealthResponse`, `Cache-Control: no-store`, enforces `workspace.read` — `401 UNAUTHENTICATED` without auth in `SHARED_STAFF`, `200` for authorized `COACH`/`ANALYST`/`VIEWER` and in `LOCAL_LOOPBACK`):
  - Backed by `<ops-state-dir>/ops_state.sqlite` (`0o600` permissions) when configured via `create_app(..., ops_state_dir=...)`, `scripts/dev.py --ops-state-dir`, or `RIFT_OPS_STATE_DIR`, and returns a truthful `UNCONFIGURED` default when omitted (never discloses secrets, tokens, private GRID IDs, or raw local filesystem paths).
  - Surfaces feed cursors, freshness age, admitted/quarantined/duplicate-skipped counts, patch sync & pending bindings (`PENDING_LATE_DDRAGON`, `PENDING_UNKNOWN_TOURNAMENT_PATCH`, `PENDING_HOTFIX`), versioned model lifecycle entries (`PROPOSED | EXPERIMENTAL | VALIDATED_FOR_SPECIFIC_USE | RETIRED`), active operational alerts (`RATE_LIMITED_429`, `AUTH_EXPIRED_401`, `NETWORK_DROP`, `STALE_STATE`, `QUARANTINED_INPUT`, `UNKNOWN_TOURNAMENT_PATCH`, `LATE_DATA_DRAGON_RELEASE`, `GATE_REJECTED`), and explicit honest status stamps (`unattended_24h_soak_status: "PENDING_DEPLOYMENT"`, `serving_admission_summary: "MODEL_NOT_ADMITTED"`, `scrim_admission_status: "SCRIM_FEED_NOT_PROVISIONED"`, `m08_serving_admission: "M08_MODEL_NOT_ADMITTED"`). [Stage 7 backend tests](../tests/backend/test_stage07_ops_and_h06.py) · [Ops recovery harness](../scripts/check_stage07_ops_recovery.py) · [H06 harness](../scripts/check_stage07_h06_harness.py)

## Phase A1 research and staff briefs

Research reads and staff brief exports require an authenticated principal with `workspace.read`. They use the existing loopback identity or staff session and return `Cache-Control: no-store`, including errors. They leave coaching state unchanged and perform no training or provider calls.

### GET /v1/research/runs

`ResearchRunsResponse` separates curated `runs` from the local `registry_models` and `promotion_decisions`. Each archive row identifies its source, split, dataset, features, baseline, calibration, coverage, limits and reason for withholding serving. The WF-092 and WF-102 rows use the WF-092 shadow G0–G8 checklist. Other rows use the research protocol. `PASS_OFFLINE` and `FAIL_OFFLINE` describe the named experiment only. `NOT_REPORTED` leaves an unreported gate undecided. The M08 row documents runtime abstention. It has no experiment results.

The historical WF-092 row preserves its original open findings. The [WF-102 audit](audits/GRID_M02_G4_G6_AUDIT.md) records G4 FAIL_OFFLINE on bans and G6 PASS_OFFLINE on the opened WF-088 data. G8 stays OPEN pending H06 and owner sign-off. Workspace serving stays locked at `MODEL_NOT_ADMITTED` and `M08_MODEL_NOT_ADMITTED` regardless of registry history. The archive requires a code update when new evidence is accepted. Without an ops runner, `registry_status` is `UNCONFIGURED` with empty lists. A configured runner with no database returns `CONFIGURED` with empty lists. Registry reads use SQLite read-only connections and omit diagnostic payloads. A read failure returns `503 SOURCE_UNAVAILABLE`.

Only `LOCAL_LOOPBACK` receives `local_preflight` with `scouting_mode` and the boolean flags `grid_archive_admitted`, `scouting_schema_v2`, `frozen_m02_matched` and `grid_open_access_key_present`. Hosted callers receive null. Presence alone does not establish entitlement. Verify Loopfeed before a live series. Private archives and frozen GRID bundles stay local.

### Interactive research workbench

Lab → Research reads the archive, `GET /v1/kb/status`, `GET /v1/patch-regimes` and `GET /v1/ops/health` independently. Retry applies to the failed source. The KB digest identifies an offline edition. Data & feeds distinguishes the latest recorded match, source receipt and build time. Unrecorded dates remain unknown. The ten immutable offline aggregate records are separate from local registry actions. The UI labels the protocol checklist GENERAL. The reset and default floor come from registration, never from a patch in the sample. Timed replay remains available to staff. Source-backed review and Delayed series require local archives. Opening Research starts no observer session.

Each run reports its `checklist` as `SHADOW` (WF-092 and WF-102) or `PROTOCOL`. The matrix preserves each `(protocol_id, model_id, run_id)` and its own G0–G8 results. Project policy locks G1–G6 remain separate. The URL filters intersect. `researchFamily=M02` includes the joint study while `researchModel=M02_L2_cond` selects three exact matches. The runs response also supplies the ordered `draft_order` and fictional `fixture_roster` for the prefix editor.

The three operations below return `401` to anonymous hosted callers with either free-tier setting. Both POSTs carry structured read inputs. Hosted authentication, tenant checks and mutation auditing remain in force. The two exact POST paths skip the hosted write audit, so reads and validation leave PostgreSQL and SQLite unchanged. Invalid input returns `422 INVALID_SCHEMA` with a field error. See the [typed contracts](../backend/rift_oracle/research_lab_models.py), [workbench tests](../tests/backend/test_wf186_interactive_research_lab.py) and [hosted probes](../tests/backend/test_wf170_hosted_security.py).

#### POST /v1/research/draft-range/compare

Both modes require integer `top_k` from 1 to 10. The UI starts at 5.

- `WORKSPACE` reads the authorized `workspace_id` at its current draft and history cutoff. Missing or inaccessible series return 404 or 403. An unrestored backup or a mismatched optional `expected_context_hash` returns `409 STALE_CONTEXT`. The response uses the workspace context hash. An unresolved acting side withholds scores as `PRIORITY_UNRESOLVED`.
- `PREFIX` requires distinct `blue_team_id` and `red_team_id`, explicit `first_pick_side`, `patch_id`, `ruleset`, `prior_map_champions` and chronological `actions` with kind, side and champion ID. `STANDARD` requires an empty prior list. `FEARLESS` excludes prior picks. IDs must be unique across both lists. The server checks all 20 steps in first and second selection order, including alternating opening bans and mirrored Red first pick. The prefix hash binds inputs, roster, edition, regime, cutoff and scoring evidence independently of the display limit.
- `fixture-1` and `fixture-2` use the 64 fictional champions. A numeric patch uses the local Riot catalog and returns 503 if unavailable. Catalog membership and portraits cannot verify historical eligibility or event disablements. `REGIME_WITHHELD`, `DRAFT_COMPLETE` and `EMPTY_LEGAL_POOL` return no candidates and null masses.

With a covered public matchup, an unbound sandbox starts from the connected Leaguepedia teams and historical patch. The prefix is hypothetical. `fixture-1` switches to the isolated tutorial. On `LEAGUEPEDIA_ARCHIVE`, descriptive B0 uses global, cross-patch action counts mapped to canonical IDs and restricted to the legal pool. The response reports `eligible_maps`, legal `eligible_actions`, `latest_receipt`, `as_of`, patch, pool basis and limits. There is no admitted public conditional bundle. `m02_status=UNMATCHED_SOURCE` leaves M02 mass, probabilities, deltas and shifts null. Rows follow B0 rank. Neither rehearsal nor GRID parameters score Leaguepedia features. A patch regime cannot authorize a model through this descriptive comparison.

On a paired active turn, `M02_L2_cond` and `M02_B0_pop` share one legal pool and action cutoff. Eligible releases precede the cutoff by strictly more than 24 hours. Recorded receipt times must be at or before that cutoff. The prefix uses the archive's default cutoff. B0 uses `(global_count[c] + 50 / pool_size) / (sum_of_legal_counts + 50)` for the current action kind. Without matching global counts, `baseline_status=UNAVAILABLE` leaves B0 values, ranks and differences null. Team priors and KB counts cannot fill this gap.

Each distribution covers only legal IDs and sums to one within 1e-9. Equal scores sort by champion ID. Paired rows follow M02 rank. Both remainders exclude the same displayed champions. Delta is M02 mass minus B0 mass, shown in percentage points. A positive shift means M02 ranked the champion higher. These estimates concern the next action. They establish neither win odds nor an optimal choice. G4 failed on bans and G8 remains open.

#### GET /v1/research/h06/packets

Returns four fixed, de-identified rehearsal pairs for `H06-C1` through `H06-C4` under `h06-kit-v1.0`. Each contains the scenario, question, matched cutoff, digest, two opaque cards and rubric. The authored cards use synthetic scenarios from the [H06 protocol](H06_EVALUATION_PROTOCOL.md). The handler reads no workspace, generates no fixture and exposes no arm identity, assignment or telemetry.

#### POST /v1/research/h06/validate-export

Send the protocol version, a reviewer role (`COACH`, `ANALYST` or `DOMAIN_REVIEWER`) and exactly one review per case. Bind each `case_cutoff` and `packet_sha256` to the returned packet. Score all five dimensions with integers 0–2 and all four guardrail counters with nonnegative integers under each of `Option A` and `Option B`. Provide a rationale, nonnegative integer `search_steps` and `latency_ms`, and a boolean `episode_location_verified` in the effort record. `MATERIAL_IMPROVEMENT` requires one preferred option. `EQUIVALENT` accepts null, `NONE` or `TIE`. A blind submission cannot assert material regression.

Success returns `valid`, `evaluated_cases`, `submission_sha256`, `normalized_submission` and `epistemic_boundary`. The browser keeps drafts in memory and downloads the validated submission locally. The file carries `AI_SIMULATED_H06_DRY_RUN` and `human_coach_validation=NOT_RUN`. Validation cannot identify arms, close G8, promote a model or activate a plan.

### POST /v1/workspaces/{workspace_id}/export

Only an authorized COACH or ANALYST can request a staff brief from the current workspace. A VIEWER receives `403 FORBIDDEN_ROLE` for staff exports. Outside loopback, current and historical viewer reads omit staff history, map and carried notes, attached findings and all tasks except unrevoked PLAYER_VISIBLE tasks. Cross-team reads return `403 FORBIDDEN_TEAM`. Missing workspaces return `404 NOT_FOUND`. A minimal request uses the safe TEAM default.

```json
{"scope": "FULL_BRIEF", "format": "MARKDOWN"}
```

- `WorkspaceExportRequest` version `1.0` requires `PLAN`, `DECISION_REVIEW` or `FULL_BRIEF` and `MARKDOWN` or `PRINT_HTML`. The response includes `schema_version`, `export_id`, `context_hash`, `format` and server-rendered `content`. The browser downloads the returned Markdown or prints the escaped HTML in a script-disabled frame. Save as PDF uses the browser print facility.
- PA19 rejects `include_raw_payload`, `include_observer_only_telemetry` and `perspective_kind: OBSERVER` with `403 POLICY_DENIED` and a recovery hint. Connected rehearsal contexts currently authorize only `TEAM` with `synthetic-team-visible` visibility. No access upgrade follows from a request flag.
- PA37 uses the TEAM monitor projection, then selects status fields only. Observer telemetry, raw evidence, internal identifiers from the source, free-form monitor summaries and derived objective deadlines are excluded. Embedded scouting assumptions are withheld together when their individual visibility cannot be established. Coach-authored notes are included as text. Check those notes for sensitive content before sharing.
- `include_monitor` defaults to true. Optional nonnegative integer `as_of_seconds` applies only to the monitor. The default follows the replay cursor or review boundary. Invalid values return 422. The export separately labels the current workspace state, plan lifecycle, active series version, decision receipts and confirmed results. An earlier monitor cutoff does not rewind the workspace. `include_correction` defaults to false. When enabled, corrections disclosed by the monitor cutoff appear in a separate addendum. Omitting the monitor also omits its cutoff and addendum.

Verification uses `tests/backend/test_phase_a1_research_and_export.py` and `node scripts/check_phase_a1_ui.mjs` after the frontend build. These checks exercise technical behavior on synthetic workspaces. Coach effectiveness and causal benefit remain unmeasured.

## Phase A2 patch horizons and optional language transport

### GET /v1/patch-regimes

Requires `workspace.read` outside the [guest allowlist](#public-competitive-free-tier-and-clash-preparation) and returns `Cache-Control: no-store`. The service reads the same local ops database as `GET /v1/ops/health`. Both expose `active_regime`. With no database, the regime endpoint returns `configured=false`, empty `regimes`, and null active regime and default floor. An unreadable store returns `503 SOURCE_UNAVAILABLE`.

The response includes `regimes` in descending numeric order, `default_floor_policy=LATEST_MAJOR_REGIME_RESET`, `default_from_patch`, `pre_reset_status=PRE_RESET_ARCHIVAL` and `model_regime_status` for the frozen M02 starter domain and registered model versions. A compatibility flag cannot admit a model. Serving remains `MODEL_NOT_ADMITTED`.

The writer classifies each registered snapshot as `MINOR_BALANCE` by default. Season launches ending in `.1` or `.01` open a `MAJOR_REGIME_RESET` unless overridden at registration. For example, registering build `27.01.1` opens `2027-S1`, selects floor `27.01` and emits a `MAJOR_REGIME_RESET_OPENED` warning. This is a registration rule, independent of calendar date. An operator can classify a mid-season patch via `PatchAnalyzer.register_patch_regime`. A `MID_SEASON_SHIFT` retains the existing floor. A major overhaul opens a new boundary. Repeated builds and late historical snapshots cannot roll back the active floor.

### GET /v1/scouting/profile and draft range

`from_patch` is an optional inclusive numeric lower bound, applied together with optional exact `patch` and the strict `released_at + 24h < as_of` embargo. Malformed patch inputs return `422 INVALID_SCHEMA`. With no explicit horizon the active reset is the lower bound. Without a reset all previously eligible patches remain available. Teams and patch choices stay discoverable at the selected cutoff.

For example, with `27.01` active, selecting `from_patch=16.22` sets `regime.crosses_regime_reset_boundary` and adds `CROSSES_REGIME_RESET_BOUNDARY` to `regime.warnings`. Read `effective_from_patch`, `pre_reset_maps`, `active_era_maps` and `pre_reset_excluded_maps` before comparing tendencies. Counts refer to the selected team. Earlier episodes carry `archival_status=PRE_RESET_ARCHIVAL`. The same horizon constrains role pools, bans, objective and spatial comparisons. An empty cohort produces no findings. Horizon-specific findings keep separate identities and preserve scope in their summaries when attached to a plan.

`GET /v1/workspaces/{workspace_id}/draft-range` adds `regime_admission_status`. For an unpinned or current-era query with a pre-reset model, `MODEL_NOT_ADMITTED_NEW_REGIME` yields `status=REGIME_WITHHELD`, no candidates, null probability totals and no historical role priors. The legal pool remains available for manual decisions. A numeric patch beyond the model domain, such as 27.01 against a 26.17 ceiling, yields `OUT_OF_DOMAIN` and withholds scores and historical priors even without a reset. An applicable reset takes precedence. A historical pin within the domain retains its existing shadow behavior. Synthetic fixture labels do not establish a numeric patch pin. Reset registration never rewrites saved workspaces, replays or `AS_KNOWN_THEN` cutoffs.

### Optional language rephrasing for agent questions

The server resolves configuration when creating the app. An explicit `language_rephraser` takes precedence. Leave this disabled unless the selected provider is authorized to receive the coaching evidence.

| Server variable | Behavior |
|---|---|
| `RIFT_LLM_PROVIDER` | Unset, empty, `none` or `disabled` uses the offline `DETERMINISTIC_TEMPLATE`. Supported opt-ins are `openai_compatible` and `gemini`. |
| `RIFT_LLM_BASE_URL` | Defaults to `https://api.openai.com/v1` or `https://generativelanguage.googleapis.com` respectively. HTTP is allowed only on localhost, 127.0.0.1 or ::1. Embedded credentials, redirects, query strings and fragments are rejected. |
| `RIFT_LLM_MODEL` | Required when enabled. Use the model name without the Gemini `models/` prefix. |
| `RIFT_LLM_API_KEY` | Required remotely, optional on loopback. Sent only in the Authorization Bearer header or Gemini x-goog-api-key header. Keep it in the server environment. |
| `RIFT_LLM_TIMEOUT_SECONDS` | Default 5 seconds, clamped to 0.5–15 seconds per socket operation. |

Only the grounded template, sections, citation summaries and immutable values, pool basis, perspective and admission status are sent. The raw question is omitted. TEAM redaction precedes transport. Abstentions skip transport. The client reads at most 32 KiB and rejects a saturated buffer. Invalid configuration, transport errors, invalid output or ClaimVerifier rejection preserve the structured card with `DETERMINISTIC_FALLBACK` and `fallback_used=true`. Automated checks cover known claim patterns. Coach review remains essential for free-form language.

Verification uses `tests/backend/test_phase_a2_llm_rephraser.py` (loopback only), `tests/backend/test_phase_a2_patch_regimes.py` and `node scripts/check_phase_a2_ui.mjs` (synthetic reset and staff sessions). These checks establish technical behavior for PA20, AG09, AG18 and PA41. PA24–PA27 and H06 coaching effectiveness remain separate evaluation gates.

## Phase B1 account sessions and Playbook spaces (WF-105, PA44)

### Mode and provisioning

Use `create_app(database_url, accounts_auth=config)` or set `RIFT_ACCOUNTS_AUTH_JSON` to a JSON object in the server environment. Defining both staff and account authentication raises `ValueError`. With neither configured, the default remains `LOCAL_LOOPBACK`. The existing token exchange stays exclusive to `SHARED_STAFF`. The development runner remains loopback-only for accounts. Use a separate database for local rehearsal and private club deployment. Local mode trusts its single operator.

- Account settings reuse `session_secret` (at least 16 characters, random per process if omitted), `session_ttl_seconds` (default 28800), `cookie_secure` (default false, always secure on HTTPS), `allowed_hosts` and `allowed_origins`. Use a stable high-entropy server secret across workers. Use TLS for club access, configure trusted origins explicitly, redact callback query strings in access logs and keep credentials out of source control.
- `allow_email_registration` defaults to true. Optional `bootstrap_users` is an array of objects with `email`, optional stable `user_id`, `display_name`, `email_verified` (default false), `status` (default ACTIVE) and at most one of `password_hash` or `password`. Prefer a precomputed salted scrypt hash. Omit both credentials for Google-only users and verify the address before provisioning a linkable identity.
- Optional `bootstrap_memberships` contains `user_id`, `team_id`, `role` (COACH, ANALYST or VIEWER) and optional `status` (default ACTIVE). Email-only lookup requires an existing verified email. Use explicit IDs for unverified accounts. Provisioning inserts missing rows and preserves existing credentials, roles and revocations. Manage later changes in PostgreSQL. Both status fields accept only `ACTIVE` or `DISABLED`. Initialization validates existing rows without changing them. Only ACTIVE users and memberships can authenticate in that team.
- Optional `google_oidc` requires `client_id`, `client_secret` and the registered absolute `redirect_uri` for `/v1/auth/oidc/google/callback`. The defaults for `authorization_endpoint`, `token_endpoint`, `jwks_uri` and `issuer` are Google's. Endpoint overrides are trusted operator configuration. Test providers use explicit loopback URLs. Token exchange and key retrieval disable redirects and proxies, pin checked addresses, allow HTTP only on loopback, cap each response at 64 KiB and share an eight-second caller deadline.

### Account HTTP contract

Responses use `Cache-Control: no-store`. Send JSON on POST, including `{}` for logout. Unauthenticated protected routes under `/v1/` return `401 UNAUTHENTICATED`. The public routes are me, session, logout, register, login and Google start/callback. Disabled providers return `403 POLICY_DENIED` for valid requests.

| Route | Request and result |
|---|---|
| GET /v1/auth/me | AuthStatusResponse with principal, allowed operations, user_id, email, memberships, google_oidc_enabled, email_registration_enabled and public_free_tier_enabled. |
| POST /v1/auth/register | Email and password in fields `email` and `password`, optional `display_name`. Returns 201 and signs in an unverified personal account. Duplicate normalized email returns 409 EMAIL_ALREADY_REGISTERED, disclosing registration. |
| POST /v1/auth/login | Same credentials without display_name. Returns 200 and selects the first active membership by join time then team ID, or personal-only context. Invalid credentials return 401. |
| POST /v1/auth/team-switch | Authenticated. Supply `team_id` or explicit null. Reissues the cookie for that active membership or personal-only VIEWER. Other teams return 403 FORBIDDEN_TEAM. Personal writing remains available. |
| GET /v1/auth/oidc/google/start | Optional `return_to` defaults to /. Only local absolute paths are accepted. Unsafe paths return 422 INVALID_SCHEMA. Returns authorization_url and state, or 302 with `redirect=true`. Sets a ten-minute HttpOnly browser binding for the latest sign-in. |
| GET /v1/auth/oidc/google/callback | Requires code, state and browser binding. Consumes state before exchange. Success sets the session and redirects with 303. Expired, replayed or invalid grants return 401. |
| POST /v1/auth/logout | Clears browser cookies and returns signed-out status. A separately copied session remains valid until expiry or credential, account or membership revocation. |

Email normalization trims and lowercases printable addresses up to 254 characters. Passwords require 12–128 characters. Storage uses `scrypt$16384$8$1$<base64 salt>$<base64 key>` with 16 random salt bytes and 32 output bytes. Missing credentials still run scrypt. Login and registration share three sliding 60-second limits per worker. Failed and pending attempts count toward 10 per client IP and normalized email pair, 30 per IP and 20 per normalized email. Success releases that attempt from all three counts. Each table holds up to 4,096 live keys. Exceeding a limit or needing a new key in a full table returns `429 RATE_LIMITED` with `Retry-After: 60`. Live entries remain in place.

Google sign-in uses S256 PKCE, single-use state and nonce, RSA signature verification (RS256, 2048–8192 bits), issuer, audience, authorized party, expiry, issue time, subject and strict verified-email checks. JWKS entries expire after five minutes and an unknown key prompts a fresh lookup. A known Google subject selects its account. A new subject can link only to an already verified, unlinked address. An unverified or conflicting address fails closed with 401. A new address creates a verified account. Email registration policy is independent of Google sign-in.

The HMAC-signed HttpOnly SameSite=Lax session is checked against current user status, a credential fingerprint covering password hash and Google subject, and the selected membership and role on each protected request. Account workspaces and observer sessions use Stage 4 team ownership. Switching teams clears the client workspace selection. Playbook requests from the browser also carry X-Playbook-Actor and X-Playbook-Team as stale-tab checks. They grant no access.

### Preparation decisions and transitions

Use Personal Sandbox to compare a win condition and fallback privately before sharing. Team Playbook records staff proposals separately from coach approval. The local coach maps to `local-team` for Playbook operations. The Playbook separates authentication modes. Another user's private ID returns 404 NOT_FOUND. Another team's ID returns 403 FORBIDDEN_TEAM. Role violations return 403 FORBIDDEN_ROLE.

Use `/v1/playbooks/blueprints` as the base path. GET accepts `scope=ALL|PERSONAL|TEAM` (default ALL) and returns `blueprints` in descending update order. POST creates a record at version 1 (201). GET `/{blueprint_id}` returns one record. Supply title, patch_id, win_condition and fallback_plan. Optional fields include scope (default PERSONAL), from_patch, era_id, league_cohort (ALL_TIER1 by default, or LCK, LPL, LEC, LCP, LCS) and ally_slots. Use up to five distinct champions and roles (TOP, JUNGLE, MIDDLE, BOTTOM, SUPPORT), each with role, champion_id and optional note. Patch and cohort are preparation labels. No empirical score, champion legality or patch applicability follows from these labels.

POST each suffix below after `/{blueprint_id}`. Updates to source rows require integer `expected_version`, increment version and return the updated blueprint. A stale version returns 409 VERSION_CONFLICT. Copies accept an optional expected_version and leave the source unchanged. The UI supplies the version for both.

| Suffix | Decision and authority |
|---|---|
| update | Partial edit of non-archived preparation fields. Personal owner, team Coach or Analyst on a PROPOSED team record. Clears the workspace link on edit. |
| publish | Copies a personal DRAFT to the active team, preserving author and source ID/version. Analyst and Coach create PROPOSED by default. Only a Coach can set `approve=true` for APPROVED. Direct team creation follows the same rule. |
| fork | Any authorized reader can copy a team record or their own private record to a new private DRAFT with source ID/version. The new author owns the fork. |
| approve | Coach only, TEAM PROPOSED to APPROVED. This does not activate a plan. |
| archive | Personal owner or team Coach. Archived records remain visible and read-only. The owner or team Coach receives `422 ILLEGAL_ACTION` on update. Fork to edit a new private draft. |
| send-to-workspace | Coach or Analyst, non-archived record and accessible workspace_id. The UI sends expected_state_version and context_ref. If omitted, the server resolves them under lock. Returns blueprint and workspace together. |

Send explicitly shares title, patch/version context, win condition, fallback and the first two ordered picks with the target series, including when sent from a private draft. The blueprint itself retains its scope. The existing fictional ASSESS transition compares the required pick with a flexible substitute at the first team pick, with manual reassessment. Both must be available before any draft action. Extra slots and notes stay in Playbook. A failed assessment rolls back the link. Success stores linked_workspace_id and a PROPOSED revision in one transaction. Review the alternatives in Strategy plan. Only a Coach can select and lock a branch and separately activate the resulting plan.

[Account tests](../tests/backend/test_phase_b1_auth_v2.py), [PA44 tests](../tests/backend/test_phase_b1_playbook_spaces.py) and [browser walkthrough](../scripts/check_phase_b1_ui.mjs) verify synthetic decisions, authorization and transitions. Real provider interoperability, human benefit and causal victory effects remain unmeasured.

## Phase B2 · Tier-1 Pro Knowledge Base (PA42)

In **Meta & patches**, compare a candidate's presence, observed blind picks and role-specific pairs across leagues before deciding which picks to rehearse. Widen the patch window explicitly to inspect archival alternatives. This independent, descriptive preparation and post-match snapshot has no replay cutoff. Never use it as historical `AS_KNOWN_THEN` input, during official stage play, for tournament legality or to activate intent. No model admission, forecast or causal effect follows from these records.

### Offline build and source boundaries

Run from this checkout in the existing development environment. Keep each input, the output and its companion receipt outside Git in private storage.

```bash
.venv/bin/python scripts/build_tier1_kb.py \
  --ddragon /private/data/16.9.1/champion.json \
  --ddragon /private/data/27.1.1/champion.json \
  --oracles-elixir /private/data/authorized.csv \
  --output /private/data/tier1.sqlite
.venv/bin/python scripts/dev.py --kb-db /private/data/tier1.sqlite
```

The example paths and versions illustrate the input format. Use only verified editions and authorized, disjoint source cohorts. The operator verifies applicability, attribution, allowed audience and expiry before enabling the store for all authorized workspace readers. Disable serving on revocation. A license tag grants no rights. No provider calls or external image requests are required.

- Repeat `--ddragon` once per canonical patch with a local official `champion.json` or `championFull.json` containing version, IDs, names, keys, tags, info and stats. Match identities must resolve in that edition by Riot ID, key or exact case-insensitive name. Supply only editions to build a structural-only store. Add `--synthetic` for fictional bundles. Serve real and synthetic inputs separately.
- Repeat `--oracles-elixir` for local CSV files. Each game must be complete within one file. A count pass supports interleaved rows. Ten distinct picks, one player per role per side, consistent results, teams, date and patch are required. Naive source dates are interpreted as UTC. Unknown release times remain null. Oracle's Elixir carries `NON_COMMERCIAL_RESEARCH_ONLY`.
- `--grid /private/data/extracted_corpus.json --tournament-to-league /private/data/mapping.json` uses only authorized Stage 1/2 series. The mapping is a JSON object from series or tournament IDs to exact admitted leagues. Missing, conflicting or excluded bindings yield `UNMAPPED_OR_NON_TIER1_LEAGUE`. Regression, incomplete, unreleased and unresolved maps stay out. Ordered draft actions and resolved roles from compact P1 telemetry (inferred) or an explicit champion-to-role mapping stay local. `GRID_AUTHORIZED_LOCAL` is subject to [GRID source admission](GRID_SOURCE_ADMISSION.md). No player or series identifiers are served.
- `--leaguepedia /private/data/cargo.json` accepts a local array or Cargo `cargoquery[].title` join. Alias fields to `GameId`, `League`, `Patch`, `DateTime_UTC`, `Winner` (1 or 2), `Team1` (Blue), `Team2` (Red), `Team1Pick1` through `Team2Pick5`, matching `Role` columns with canonical roles and optional `Ban`, `FirstPickSide` and `GameNumber`. Retain source links, revision and attribution to Leaguepedia contributors with the local export. Adapted aggregates carry `CC_BY_SA_3_0`. There is no fetch helper.
- Side-relative slots alone leave global step order unknown. Provide verified `first_pick_side` or consistent side-specific `firstpick` flags for Oracle's Elixir. Blind classification additionally requires explicit turn-time evidence (`pickrole1..5` in an enriched CSV or GRID `prefix_role`). Only prior opposing picks enter the comparison. Missing evidence yields `UNKNOWN`. Never populate these columns from final positions. Final positions describe the played matchup.
- Identical provider IDs with identical data count once. Conflicting copies fail the build. Matching ten-pick sets across providers on the same league, patch and UTC day are withheld as ambiguous. This conservative check cannot resolve all overlapping feeds. Operators must reconcile identities before combining sources.

The [builder](../scripts/build_tier1_kb.py) sorts normalized input, precomputes directed pairs and publishes each closed SQLite file and `.sha256.json` receipt via atomic replacement with mode `0600`. Reproduce checksums with the same inputs and SQLite runtime. The API uses `--kb-db` or `RIFT_KB_DB_PATH`, verifies the receipt on generation changes, requires a rollback-journal header and opens with `mode=ro&immutable=1`. Publish by replacement only. A WAL header is rejected even after a clean close. Missing, damaged, mismatched or partially published generations fail with `503 SOURCE_UNAVAILABLE`. Rebuild to recover.

### Read endpoints

Reads require `workspace.read` outside the [guest allowlist](#public-competitive-free-tier-and-clash-preparation) and return `Cache-Control: no-store`. Every successful response identifies `TIER1_MAJOR_ONLY`, the admitted leagues, selected cohort, `NON_TIER1_AND_ACADEMY_EXCLUDED`, `DESCRIPTIVE_PRO_COHORT`, synthetic flag, snapshot digest, match license tags, league counts and store-wide quarantine counts. Choose `league=ALL_TIER1` (default), `LCK`, `LPL`, `LEC`, `LCP` or `LCS`. Other cohorts return `422 INVALID_SCHEMA`. Academy and Tier-2 competitions, other leagues and invalid matches are quarantined separately.

| GET path | Result |
|---|---|
| `/v1/kb/status` | Full inventory, available editions, distinct structural champion count, active reset and cohort totals before horizon filtering. Without configuration this returns 200 with `configured=false`, null digest and empty counts. |
| `/v1/kb/champions` | Observed picks, bans, presence, blind and response counts, win records and profiles. Zero cohort matches returns structural profiles across roles from the latest edition inside the window, if available. |
| `/v1/kb/champions/{champion_id}/relations` | Riot ID, structural profile, same-team synergies and opposing matchups by partner role. Wins refer to the focal champion. The UI previews up to six per group by observed games. |
| `/v1/kb/matchups` | Directed stage records with optional league, inclusive patch bounds and limit (default 30, maximum 100). The public read excludes private team data. |

### Ordered matchup filters

Use `mode=1v1` with a single lane, `champion_id` and `opponent_id`, or `mode=2v2` with `lane=BOT_2V2` (Bottom, Support) or `lane=MID_JGL_2V2` (Middle, Jungle). In 2v2 the ordered sides are (`champion_id`, `ally_partner_id`) and (`opponent_id`, `opponent_partner_id`). A first ID alone retains the original membership filter for either role on that side. A partner alone filters the second role. With both IDs, each role must match before grouping and applying the limit. Repeating a normalized ID or supplying a partner in 1v1 returns 422 `INVALID_SCHEMA`.

The public URL restores `mode`, `lane`, `league`, `champion`, `opponent`, `allyPartner`, `opponentPartner`, `fromPatch` and `toPatch` on reload and history navigation. A portrait commits immediately. The active role requests up to 250 champions for the same league, bounds and KB edition. The pool ranks presence or smoothed win rate. With at least 30 observed role games, flex picks below three games and 0.5% of role games start hidden. Search also includes unplayed catalog entries. Missing role data is labeled. The coach can change the pair, widen the sample or inspect the kit before testing a response in Forge.

Both champion paths accept inclusive `from_patch`, `to_patch`, `role=ALL|TOP|JUNGLE|MIDDLE|BOTTOM|SUPPORT` and `limit=1..250` (default 200). Numeric versions treat `27.1` and `27.01` identically. The active major reset supplies the default floor. An omitted ceiling allows the latest available edition. Inverted ranges fail with 422. The horizon reports excluded and included archival matches and active-era counts separately, with `PRE_RESET_ARCHIVAL`, `CROSSES_REGIME_RESET_BOUNDARY` and `NEW_REGIME_INSUFFICIENT_PRO_SAMPLE` as applicable. A wholly archival window does not cross the reset.

Role filters constrain the focal pick. Bans have no observed role. Presence divides observed picks plus bans by selected matches and can undercount incomplete ban coverage. Blind rate uses only classified picks. Lane gold at 15 minutes is averaged over observed values only, with an explicit denominator, and is attributed only to direct same-role matchups. Raw wins and games accompany shrinkage `(wins + 5) / (games + 10)`, a Wilson 95% interval and `sparse_support` below five games. Zero games yields null rate and interval.

`DDRAGON_DETERMINISTIC_STRUCTURAL` describes a versioned heuristic. AD/AP normalizes attack and magic ratings (neutral split for two zero ratings). Defense and class tags weight engage and peel. Attack range thresholds are 250, 500 and 600. Class tags proxy waveclear and scaling. These proxies do not measure actual damage, ability reliability or win probability. Cosmetic portraits come from the local catalog independently of historical evidence.

[Adapter tests](../tests/adapters/test_phase_b2_kb_adapters.py), [serving checks](../tests/backend/test_phase_b2_kb_serving.py) and the [browser walkthrough](../scripts/check_phase_b2_ui.mjs) exercise PA42 offline with synthetic inputs. They verify cohort and reset boundaries, uncertainty, permissions and the ability to compare alternatives for PA24. Real-feed coverage, coaching effectiveness under H06 and causal victory effects remain unmeasured.

## Phase B3 Draft Forge (WF-107, P12, PA40 and PA44)

Use **Prepare & Scout → Draft Forge** before a series or during rehearsal to compare an opening pick, a five-role blueprint and possible replacements for later maps. Both branches live in the current editor. The first visit to B copies A. Undo removes the last selection in pick order. Save a branch before leaving. Switching branches compares the last evaluated alternative under the same filters, opponent, workspace context, reset and KB generation.

### Evaluation

`POST /v1/draft-forge/evaluate` requires `workspace.read` outside the [guest sandbox](#public-competitive-free-tier-and-clash-preparation). It returns a preparation view with `Cache-Control: no-store` and changes no workspace, draft or plan. The following request compares jungle candidates against a manual top pick.

```json
{
  "league": "LCK",
  "from_patch": "27.01",
  "ally_slots": [{"role": "TOP", "champion_id": "C01"}],
  "next_role": "JUNGLE",
  "unavailable_champions": ["C07"],
  "opponent_frame": {"mode": "MANUAL_DRAFT", "slots": [{"role": "TOP", "champion_id": "C06"}]},
  "sort_by": "SYNERGY",
  "override_scope": "ALL",
  "limit": 40
}
```

The IDs above are fictional. Choose distinct roles and champion IDs per side. Supply an open `next_role` until all five slots are occupied, then omit it or send null. Picks on either side and unavailable IDs cannot overlap. Invalid combinations, cohorts and inverted numeric patch ranges return 422. The B2 league and inclusive horizon rules apply. A live reset supplies the default floor. Deliberately widening the floor exposes archival and active counts and the boundary warning. Search precedes the limit (1–200, default 40). Forge requests up to 200 candidates so name and ID filtering can cover the current edition locally.

For a selected role, the default `PRESENCE` sort orders by games in that role before overall presence. The rail groups fewer than five role games under Rare. An empty lineup already lacks engage, peel and waveclear. A single slot cannot establish team damage concentration. A missing profile has null `structural_fit` and sorts last by fit. If a bound workspace's KB summaries include missing release times or releases at or after the history cutoff minus 24 hours, `AS_KNOWN_THEN_CUTOFF_WITHHELD` suppresses those summaries and pairs.

The four evidence layers support different decisions.

1. **Tier-1 observations.** One verified, read-only KB generation supplies role-specific pick records, directed ally pairs and matchups from the ally perspective. Each displays wins/games, a shrunk rate with prior weight 10, Wilson 95% interval, sparse status below five games, and observed lane gold delta at 15 minutes with its own denominator. One win in one game gives 6/11 and a Wilson interval of approximately 20.7–100%. Zero games gives null rate and interval. Unresolved enemy roles pool counterpart roles. The selected sort is presence, smoothed win rate, blind rate, mean observed shrunk synergy, structural gaps closed or roster comfort. For `WIN_RATE`, measured rates come first, descending. Ties use games, presence, synergy, matchup and structural fit in descending order, then stable champion ID. Other ties use mean observed synergy and matchup rates, structural fit, presence, games and stable champion ID. Unknown pair rates and fit sort after measured or covered alternatives. These orderings do not predict victory.
2. **Structural passport.** The latest in-window Data Dragon edition supplies tag/stat proxies even on Day 1 with zero games. Coverage identifies missing profiles. A mean damage share of at least 70% flags concentration. Engage below 0.65, peel below 0.50 and no HIGH waveclear flag gaps. Partial drafts show provisional hints. For Maps 2–5, a sole initiator, high waveclear source or majority AD/AP threat requires at least two fully covered slots. Up to three eligible alternatives prioritize retained anchor functions, then proximity in damage, engage, peel, range, waveclear and scaling. Recheck role suitability, event restrictions and confirmed history before committing.
3. **M04 admission.** `M04_factorized_comp` returns null estimate and `MODEL_NOT_ADMITTED` or `MODEL_NOT_ADMITTED_NEW_REGIME` for horizons reaching an active reset. G0–G8 remain mandatory.
4. **Coach judgment.** `COACH_OVERRIDE` attaches the writer, timestamp, tier and weight separately. With `ALL`, personal takes precedence over team for the same slot and champion. Choose `TEAM`, `PERSONAL` or `NONE` to isolate the effect. Only roster ordering uses SIGNATURE +2, COMFORT +1, PRACTICING −1 or AVOID −2 plus the bounded delta. Unannotated picks have zero priority adjustment. Counts, intervals and structural metrics remain unchanged.

Without an in-window universe, the editor can use an authorized `pool_workspace_id`, the local cosmetic catalog or the explicitly synthetic rehearsal pool. These fallbacks provide identities only. Missing profiles produce `MISSING_STRUCTURAL_DATA`. An unconfigured KB reports `kb_configured=false`. A broken configured generation fails closed with 503. Neither portraits nor stage presence establish eligibility.

`opponent_frame.mode` accepts `NONE`, `MANUAL_DRAFT` or `WORKSPACE_SCOUTING`. The last requires `workspace_id` and reads the authorized series state. It restricts the pool to the series and excludes confirmed Fearless history, current picks and bans. Stage 2 fictional opponent role leaders use the workspace history cutoff and embargo when source identities match. Stage 3 reports the acting team's shadow range with admission and regime status. Only opponent PICK turns contribute hypothetical M02 threats. A predicted pick never consumes a champion. A withheld range remains empty. Cross-team reads return 403.

### Roster storage and proposal handoff

All routes below use the signed-in principal or local coach and return `Cache-Control: no-store`. Browser requests use the B1 actor/team headers to reject stale tabs with 401.

| Method and path | Effect |
|---|---|
| GET `/v1/draft-forge/roster-overrides?scope=ALL` | List accessible personal and active team rows, optionally filter by PERSONAL or TEAM. |
| GET `/v1/draft-forge/roster-overrides/{override_id}` | Read one authorized row including attribution. |
| POST `/v1/draft-forge/roster-overrides` | Atomically insert or revise by auth mode, scope owner, player_slot and champion_id. Supply comfort_tier, optional player_label, note and coach_weight_delta in [−1, 1]. |
| DELETE `/v1/draft-forge/roster-overrides/{override_id}` | Remove the authorized record and return it. |

Personal rows are owner-only, including for coaches (404 for other users). Active team members may read team rows. Team writes require `workspace.assess` (Coach or Analyst), with 403 for other teams or insufficient role. Loopback uses `local-team`.

B1 create, update and read payloads accept nullable `opponent_frame` and `structural_passport`. The saved passport is an editor snapshot, never model input or proof of current applicability. Changing slots or patch context clears it unless replaced. Publishing explicitly copies a personal draft as a team proposal without sharing personal comfort rows. Sending uses the B1 versioned assessment and the first two picks in selection order. The linked plan is `PROPOSED` with null activation. Review the required and flexible alternatives in Strategy plan. Coach activation remains separate.

[PostgreSQL tests](../tests/backend/test_phase_b3_draft_forge.py) and the [Chromium walkthrough](../scripts/check_phase_b3_ui.mjs) use offline synthetic inputs for PA40 and PA44. They check evidence separation, sparse and zero-support decisions, scope, exclusions and proposal lifecycle. Real-world roster fitness, H06 decision quality and causal benefit remain unmeasured.

## Phase B4 · Pro SoloQ and private scrims (WF-108, PA43)

In HOSTED_TEAM, the [public demo boundary](RIOT_PRODUCT_REVIEW.md) takes precedence. Authenticated practice reads report configured=false, alias inclusion is disabled and matchup rows carry no practice references. Stage records remain available. Club scrims keep their own team authorization.

In a separately configured private analysis environment, open **Meta & Intel → Pro SoloQ & Scrims** with or without an active series. A coach can check whether an opponent's practice merits preparing a response and compare the club's prior experience on a proposed pick. Draft Forge shows separate practice and private-history cards alongside unchanged stage evidence. Neither input changes stage counts, candidate ordering, model admission, plan activation or PA37 exports. In the synthetic PA43 case, 12 verified practice games on 27.01 coexist with zero stage matches. Practice volume alone cannot establish a competitive pick, player readiness or victory benefit.

### Offline roster and Match-V5 admission

Use authorized private files outside the checkout and cloud sync. The B2 builder accepts two additional flags together. Omitting both preserves the B2 build. Stage sources remain optional.

```bash
.venv/bin/python scripts/build_tier1_kb.py --output /private/path/tier1.sqlite \
  --ddragon /private/path/champion.json --soloq-roster /private/path/roster.json \
  --soloq-matches /private/path/matches.json
```

- Supply JSON arrays or objects containing `accounts` and `matches` arrays respectively. Each roster entry supplies `pro_player_id`, `player_name`, `team_id`, `league`, `role`, `provider_puuid`, `region`, `link_status`, `verification_source` and an offset-aware `verified_at_utc` for verified links. The operator must establish current Tier-1 status, region, account provenance and high-elo scope. Queue 420 alone establishes no rank. Ambiguous IDs or account links among Tier-1 candidates are quarantined. Excluded leagues do not participate in duplicate or public-label checks. Never put provider identifiers into public labels or verification notes.
- Match-V5 records use `metadata.matchId` and `info` with `gameVersion`, `gameStartTimestamp` or `gameCreation` in milliseconds, `queueId=420` and `participants`. The adapter resolves Riot IDs, names or keys against the supplied patch edition. Provide matching patch numbering. Unresolvable editions, leagues outside LCK/LPL/LEC/LCP/LCS, academy records, invalid results, other queues and untracked participants contribute no games. The unit is one tracked player in one match. Identical repeats count once. Conflicting player-game identities fail publication.
- Only the offline builder writes `kb_pro_player_accounts` and `kb_pro_soloq_matches`. Both reside in the external mode-0600 snapshot. The reader verifies the receipt and opens SQLite with `mode=ro&immutable=1`. SoloQ quarantine counts appear separately in the build receipt. No provider PUUID is selected for HTTP output.
- **CI03** remains `NOT_VERIFIED_PRODUCTION_KEY_REQUIRED`. The [Riot client](../backend/rift_oracle/adapters/kb/riot_soloq.py) requires an explicit credential or operator-provisioned `RIFT_RIOT_API_KEY`. No app startup, build or UI action polls Riot. Automated production polling requires product approval. The client restricts regional routes, pins validated addresses, disables proxies and redirects, caps bodies at 256 KiB and uses one deadline across retries. A 429 sleeps for the supplied integer delay up to five seconds. Longer waits, exhausted retries or inadequate deadline fail closed. Loopback overrides serve local fixtures only.

### GET /v1/soloq/signals

Requires `workspace.read`. All four B4 endpoints use `Cache-Control: no-store`. Both GET routes reject duplicate and unknown parameters. Numeric `from_patch` and `to_patch` are inclusive. An omitted floor uses the active reset, if registered. The horizon reports active, archival and excluded counts with `PRE_RESET_ARCHIVAL` and `CROSSES_REGIME_RESET_BOUNDARY` as applicable.

Use `league` (default `ALL_TIER1`), `role` (played position, default `ALL`), exact `team_id`, `champion_id`, optional offset-aware `as_of_utc`, and `limit` (1–100, default 50 per list). Tracked account counts reflect the selected league and team. By default only `VERIFIED_PRO_ACCOUNT` contributes. Opting into `include_unverified_aliases=true` adds `UNVERIFIED_ALIAS` with an explicit warning and split counts. `RETIRED` always stays excluded. The roster is a snapshot. A play-time cutoff does not reconstruct historical verification knowledge.

The reference defaults to the latest admitted play in the filtered window. The last seven days exclude the lower endpoint and include the reference. Later games are excluded. `first_seen_on_patch` gives the earliest observed UTC play in the selected window. Champion order uses games, seven-day games and champion ID. Player/champion/role alerts require five games overall or four within seven days. Top items and runes report the five most observed positive IDs with numeric tie breaks. The empty state returns 200 with `configured=false` for no KB and `true` for a valid B2-only KB. A damaged configured store returns `503 SOURCE_UNAVAILABLE`.

### Historical club metadata and CI06

Only import authorized club material on the club server. Club consent and live telemetry remain separate gates. The API reports `PRIVATE_CLUB_SCRIM`, `TEAM_PRIVATE` and `SCRIM_FEED_NOT_PROVISIONED`. It never contacts external services for a scrim. The session supplies the partition (auth mode and selected team, or `local-team` for loopback). The client sends `X-Playbook-Actor` and `X-Playbook-Team` on scrim requests. Stale identity returns 401.

| Method and path | Behavior |
|---|---|
| GET `/v1/scrims` | Team history and ally-only champion summaries for the patch range. Viewers may read. Personal-only sessions receive an empty list with `team_required=true`. |
| POST `/v1/scrims/import` | Coach or Analyst with `workspace.assess`. Supply `source_format`, `ally_side` (BLUE or RED), optional `opponent_label` and `note`, and one metadata input. Returns the authored record. |
| DELETE `/v1/scrims/{scrim_id}` | Same write authority. Removes only a matching row in the active partition. Missing and foreign records both return `403 FORBIDDEN_TEAM`. |

A team is mandatory for writes (403 `FORBIDDEN_TEAM`). Team viewers receive 403 `FORBIDDEN_ROLE`. PostgreSQL stores normalized metadata and attribution in `rift_scrim_match_metadata`. SHA-256 covers canonical UTF-8 metadata with sorted object keys and parsed ROFL stats, excluding annotations, side selection and binary padding. A repeated digest in one partition returns 409 `DUPLICATE_SCRIM`. Another team may independently import that input. Malformed fields, inconsistent outcomes, duplicate champions, repeated known roles on one side and oversized metadata return 422 `INVALID_SCHEMA`.

For all three formats, null, blank, `INVALID` and `NONE` positions (case-insensitive) leave the role unknown unless a fallback position is available. Other unrecognized roles return `422 INVALID_SCHEMA`. Explicit null timestamps remain unknown.

- `ROFL_HEADER` accepts `rofl_header_base64` for at most the first 65,536 bytes or a `payload` object. The parser checks ROFL1 magic and little-endian size, offset and length at byte 262. The complete unencrypted JSON block must fit the prefix. It reads `gameVersion`, `gameLength` in milliseconds and `statsJson` (array or embedded JSON) using TEAM, SKIN, WIN and available position. Missing creation time remains null. No replay chunks are decoded or stored.
- `LCU_JSON` accepts `payload` with `gameVersion`, `gameCreation` in milliseconds, `gameDuration` in seconds and participants with teamId, championName or championId, position and boolean win. Team 100 is BLUE and 200 is RED. Numeric-only champion IDs remain literal. Use consistent IDs for cross-file comparison.
- `GRID_SCRIM` is a local club summary. Picks are IDs or objects with `champion_id` and optional `role`. Each side allows up to five picks and at least one ally is required.

```json
{
  "source_format": "GRID_SCRIM",
  "ally_side": "BLUE",
  "opponent_label": "Fictional Moon",
  "payload": {
    "patch_id": "27.01",
    "played_at_utc": "2027-01-12T12:00:00Z",
    "ally_picks": [{"champion_id": "C1", "role": "TOP"}],
    "enemy_picks": ["C2"],
    "outcome": "WIN",
    "duration_s": 1500
  }
}
```

Both practice summaries show wins and games, shrinkage `(wins + 5) / (games + 10)`, the Wilson 95% interval on observed results and `SPARSE_SUPPORT` below five games. The [parser and transport tests](../tests/adapters/test_phase_b4_soloq_and_scrim_parsers.py), [PostgreSQL and export checks](../tests/backend/test_phase_b4_soloq_and_scrims.py) and [browser walkthrough](../scripts/check_phase_b4_ui.mjs) use synthetic data and loopback only. Real account verification, production entitlement, club consent, live feed admission and H06 human decision effectiveness remain unverified.
