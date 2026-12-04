# Connected two-map fixture

`two_map_v1.json` is the sole source for the first executable rehearsal. Every team, champion label, event and outcome is fictional. It tests integration, not predictive quality or official tournament legality.

The custom best-of-three ruleset has a 48-entry fictional universe, a 20-action draft, global carryover of confirmed picks, and no carryover of prior bans. All champions are unconstrained flex choices; role feasibility is not claimed. The supplied two maps produce a terminal two-win series.

Event occurrence and disclosure are separate. At game time 20:00, the fixture's map outcome has occurred but is unavailable until 20:01. Before that disclosure, snapshot endpoints and replay summaries must not reveal the winner. Synthetic UTC instants derive from the declared fixture base and a one-hour map offset. They are invented test inputs, not historical live receipt records.

The runtime returns catalog metadata and only the admitted event prefix. The complete fixture remains a development artifact and is never served as a live/replay API response. `FIXTURE_SHA256` in the loader is computed from the retained bytes for provenance.

`manifest.json` retains the source checksum, declared perspective/availability, and expected decision checkpoints. The checksum protects the retained fixture identity; snapshot hashes separately include only admitted events, so an undisclosed future tail cannot influence the current semantic state.

## Series planning fixtures

[Series rehearsals](series_rehearsals_v1.json) pins the local scenario IDs, formats, fictional results and 16 extra champions used in the 64-champion planning profiles. Each map reuses the first fixture map’s event schedule. Game IDs, source lineage, map clocks and the disclosed winner belong to the selected scenario. The original 48-champion fixture and its two source maps retain their original bytes.

[Plan assessment](plan_assessment_v1.json) contains the independently authored scouting records and a single fictional patch change. C07’s river setup moves from 09:00 to 09:30. [Later-map cohorts](later_map_cohorts_v1.json) supplies separate fictional observed records for conditional pick counts. Hypothetical paths never enter those counts. The original two-map and BO3/BO5 profiles use a fixed order and global confirmed-pick carryover.

[First Selection](first_selection_v1.json) gives the opening selection right to Ember. Each later right goes to the previous confirmed loser. Map sides have a separate schedule. The resolved BO3 exercises a Red first pick and a side swap. The other profiles leave either draft priority or map sides unknown. All three use the same global Fearless rule.

[Draft cohort](draft_cohort_v1.json) supplies ordered fictional picks, side assignments, role evidence and disclosure cutoffs for the two-patch comparison. Its observations are independent of the current rehearsal and of the historical GRID sample.
