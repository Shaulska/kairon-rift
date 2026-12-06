# KR-GRID-01 v3 · Stage 1B registration

## Decision and prior exposure

Choose option A, direct monotone zero. The WF-081 repeat audit returned NO_GO for fresh acquisition and blind labeling under v2. Before this registration the audit had observed first full clocks of 600–660 on 6/113 valid early maps, 661–900 on 105 and 901–1200 on two. Its projected strict-direct coverage was 112/148 and 59/80. These are design inputs from exposed data. Independent method accuracy still requires new evidence.

Use the exact [v2 selection and D−1 comparison](STAGE01_REMEDIATION_PROTOCOL.md), including the registered early reference series, disclosure lag, strata and bootstrap. Bind the unchanged v2 draft evidence by hash. Registration copies the original metadata selection byte for byte into a separate private v3 study. Check the historical receipts before reading early archives. The old 60 provisional series remain ineligible. No acquisition, blind labels, control opening, model fitting or Stage 2 is authorized by this registration.

## Team-map evidence

The target is a team's acquisition by game clock 600 s inclusive. Apply unique deliveries in physical envelope/event order in one valid session. YES uses an attributed capture with exactly one game or a positive typed team counter at or before cutoff. A complete objective collection in the first authoritative full map snapshot at or after 600 can establish NO for that team. The snapshot requires includesFullState=true, seriesState.valid=true, a single matching game, game.started other than explicit false, and the two distinct registered team IDs. A present complete collection with zero acquisitions, including an empty collection, establishes zero under cumulative monotonicity. A missing or malformed collection, a positive count first seen later, or an ambiguous order withholds NO. Never search later snapshots for a more favorable zero. No opposing-team imputation or assumption of complete capture-event delivery.

Require observed clocks bracketing 300–600 with maximum adjacent gap 30 s. Keep cutoff_seconds=600 distinct from witness_seconds and available_line. A replay sees a result only from its evidence cursor. A later event at exactly 600 can supersede an earlier provisional zero. A clock decrease to 600 or below invalidates the map. Any decrease above 600 before or at the first witness blocks NO. A later rollback wholly above 600 preserves an established outcome. An intervening attributed capture or counter rise affects only its team. Unattributed or undated captures can block both. An explicit linked reversal, unresolved relevant reversal, contradictory counter or invalid session withholds affected outcomes. Conflicting duplicate envelope bytes or event content anywhere in the archive invalidates both outcomes. Retain unknowns and reasons in all denominators.

## Predeclared gates

Require at least 70% known team-maps and at least five each of YES and NO **in each** early cohort (148 and 80 team-maps). This prevents pooling from hiding failure on portability and excludes a single accidental negative. With an expected direct-evidence ceiling near 75%, 70% allows modest sampling variation. Keep the blind stop threshold below 50%, the agreement and contradiction stops, and separate coverage from agreement. Limited method progression needs at least 70% coverage on the independent frame, both known focal reference classes, at least 95% primary agreement, exact two-sided 95% lower bound at least 90%, verified mechanics and zero verified contradictions. The v2 map/series volume gates for a single profile and the independent-frame requirement still apply. Draft and comparison keep their operation-specific v2 gates. An early pass authorizes repeat audit only.

## Instructions for an independent analyst after a separately authorized opening

1. Work in private on the prospectively registered frame. Use the source-order observer with `observer INDEX --through 600 --step` for cutoff evidence. Record both team answers at this cursor.
2. Use `observer INDEX --through witness --amendments` for the first authoritative full record and retrospective integrity review. Review state validity, started state, game multiplicity, attribution, reversals, counter history and delivery conflicts. Track the physical order of all events sharing a clock or line. Missing evidence yields UNKNOWN. Keep actual evidence line and clock apart from the 600 s target.
3. Enter both team answers by hand, one private JSON row per team with series_id, session, game_id, team_id, label and reason. Seal the analyst file before the independent extractor preparation. The extractor command writes its own private answer file and preparation receipt without printing labels. Seal that file separately, then compare. Never copy or inspect the other party's answers before sealing.
4. Report the full three-class matrix, abstentions, reasons, primary focal exact agreement interval, coverage and mechanics separately using the v2 assessment definition and v3 thresholds. Retuning after opening requires a new independent frame. H06 and coaching benefit remain unmeasured.

## WF-084 analyst clarification after registration

The 30-second maximum observation gap gates only a NO from the first authoritative full snapshot. Direct positive evidence at or before 600 seconds can establish YES across a larger gap, subject to the existing attribution, clock and integrity checks. In cumulative team objectives, `slayDragon` covers elemental drakes and Elder. A newly observed total below the sum of observed subtype counts is a counter conflict.

Review a reversal when the event identifies the selected game or links to a previously attributed dragon capture on that map in the same session. A mapless reversal with no such link has no established bearing on the selected map. An unlinked dragon reversal on the selected map still withholds the affected team outcome, or both outcomes if attribution is unresolved.

The registered protocol ends immediately before this heading's separating blank line. Its original bytes have SHA-256 `2ccbd914252dabc03cc65fde78191b8ad7d0f0a41d4f139d89c18a734feb119b`. This post-registration note accompanies the corrected implementation. The historical registration and feasibility receipts remain bound to their original protocol and implementation.
