# Game 2 coach rehearsal

**Decision.** FlyQuest picks first after winning the opener. Can Cloud9 field a top laner who covers both priorities, keep a playable Game 3 pool and act on the river mistake?

Use a fresh **Start Game 2 practice** in Coach mode. The BO5 opener, rosters and staff note are fictional. A competitive team name does not establish that a practice event happened. The times below are a demo outline. They do not measure coaching speed.

## Reading the compact view

- Hover over a lane symbol or enable **Show role names** in the expanded sidebar. On a phone, open **Workspace** first. The preference stays in this browser when local storage is available.
- A lock on a champion marks an unavailable pick. Use **Unavailable** to inspect those champions and select one to check the reason. Selection is a preview.
- Read the changed roles first in the next-game comparison. **Same in both drafts** lists a shared pool once. A highlighted fraction indicates two or fewer listed picks left. Check the role symbols beside **Prepare a fallback**. A listed pool describes coverage. Player performance remains uncertain.
- In opponent scouting, expand the champion under **Availability at first team pick** to separate bans, earlier picks and unknown cases. Check the cutoff and the sample before using a frequency.

## A 2 minute 50 second demo

| Time | Show | What the coach can verify |
|---|---|---|
| 0:00–0:20 | Open **Review & Carry → Map 1**. Return to **Draft**. | Cloud9 trails 0–1. Ten picks are gone. At 05:20 bot could not move to river. |
| 0:20–0:45 | With a matching archive, open **Scout opponent**. Select the game and inspect the sample, patch and cutoff. Use **Attach … observation**, choose the effect and write the assumption. Without history, state the unknown and continue with the two practice targets. | Count selections over all maps and again when open at the team's first pick. Check actual first-overall selections separately. A conditional frequency alone cannot predict the opponent's first pick. |
| 0:45–1:20 | **Set starting five** → register the preset. Choose **Assess a series plan**, compare Rumble and Jayce, then **Change starters**. Put Bram in TOP, apply and **Reassess with current five**. | Kira has 0 of 2 targets in the listed pool. Bram has both. Confirming a lineup and checking coverage answer different questions. |
| 1:20–1:55 | Compare the next-game columns and name the tightest roles. Expand **Stress test**. If FlyQuest bans Rumble and first-picks Jayce, try Ornn. Return to the original comparison, read the confirmation and lock the Jayce branch. Ask **What stays open for TOP next game?** | The stress test previews two picks and leaves eight unspecified. It changes no recorded turn. Locking the original branch records all 20 turns. Both teams spend picks. Bans return if Game 3 occurs. |
| 1:55–2:25 | Use **Use Map 1 note**. Choose JUNGLE, phase *First dragon setup*, condition *Mid and bot can move*, action *Enter river together*, fallback *Trade for top-side vision*. Save, inspect the player count and edit visibility deliberately. | The earlier timestamp is staff provenance. Only intended tasks belong in the player brief. Review the wording for private details before issuance. Activation and player export are separate actions. |
| 2:25–2:50 | Activate, use **Map log & result** to record the practice result, then mark the task **Condition absent** if lanes could not move. Show the opener fix in PyCharm and its regression test. | The outcome is a staff report. There is no automatic telemetry in a manual series. An absent condition differs from missing an instruction. |

### Checks worth showing

- With the offline 173-champion catalog, 163 are open after Game 1. Ten picks and ten bans leave 143 on the completed Game 2 board. The ten temporary bans expire, leaving 153 for a possible Game 3. Compare the **names** per starter even when both totals match.
- In the offline Jayce branch, Renekton also goes to the opponent. Bram keeps Aatrox, Jax, Ornn and Rumble. The [alternative test](../tests/backend/test_reserve_answer.py) uses an opposing Ambessa and leaves Renekton available. Read the actual board before quoting a number.
- **Test … in plan** prefills a draft choice. Check that the attached observation carries the correct champion, game, scope, both denominators and source dates. Draft Forge shows the current series context and asks before switching to general meta.
- For older sessions with no archived opener, use the labelled summary of saved facts. Retry a transient failure. The recorded original result and any later correction have different meanings.
- Use the timed synthetic replay for a playback demonstration. Local source review requires its own configured runtime. Keep private match data out of demonstrations.

## Reproduce locally

Use the [local setup](../README.md#run-locally). Install Playwright Chromium or set RIFT_BROWSER_EXECUTABLE to an installed Chrome binary. Run from the repository root.

```sh
npm run build --prefix frontend
.venv/bin/python -m pytest -q tests/backend/test_draft_practice.py tests/backend/test_reserve_answer.py tests/backend/test_leaguepedia_archive_workflow.py
.venv/bin/python scripts/check_coach_experience.py
node scripts/check_pr3_match_series_ui.mjs
node scripts/check_pr4_forge_intel_ui.mjs
node scripts/check_phase_b3_ui.mjs
```

The coach check uses temporary PostgreSQL, a fictional archive and browser screenshots under .test-artifacts/coach/. Remote-mode navigation in this run uses a simulated authentication response. The two-tab check delays refresh while another tab revokes the brief. These checks establish reproducible behavior on the tested browser.

## Pilot worksheet for 3–5 coaches or analysts

**Status · human_coach_validation NOT_RUN.** This exploratory exercise is separate from the [pre-registered H06 evaluation](H06_EVALUATION_PROTOCOL.md). It leaves the registered cases and scoring unchanged.

Recruit staff with consent, record their roles and use anonymous IDs. Prepare two unfamiliar matched series with the same information budget, cutoff rules, legal pools and permitted evidence. Counterbalance both the case and the order of the usual staff workflow and Kairon. Give neither arm developer hints. Start the timer when evidence becomes available. Stop at the submitted plan. Use a 90–120 second interval only as a proposed between-game target.

| Prompt | Accept a decision when |
|---|---|
| Prepare for an opponent priority | The coach names the sample, caveat and response if the target is denied. |
| Field a five and plan for the next game | The coach separates legality from player coverage, accounts for both teams and returns bans correctly. |
| Carry one lesson forward | A role has a checkable condition, action and fallback. The player copy excludes private staff context. |

Two independent reviewers score anonymized responses against the same criteria before revealing the condition. Accept multiple justified strategies. Record disagreements. The primary descriptive measure is the number of executable, supported decisions accepted by both reviewers out of three per case.

| ID / role | Case / order | Workflow | First correct conclusion (s) | Submitted (s) | Accepted / 3 | Errors / unsupported claims | Help / manual transfers | Friction |
|---|---|---|---|---|---|---|---|---|
| | | | | | | | | |

Report individual differences, common blockers and sample limitations. A small pilot cannot establish causal changes in win rate.
