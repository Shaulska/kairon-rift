# Connected two-map fixture

`two_map_v1.json` is the sole source for the first executable rehearsal. Every team, champion label, event and outcome is fictional. It tests integration, not predictive quality or official tournament legality.

The custom best-of-three ruleset has a 48-entry fictional universe, a 20-action draft, global carryover of confirmed picks, and no carryover of prior bans. All champions are unconstrained flex choices; role feasibility is not claimed. The supplied two maps produce a terminal two-win series.

Event occurrence and disclosure are separate. At game time 20:00, the fixture's map outcome has occurred but is unavailable until 20:01. Before that disclosure, snapshot endpoints and replay summaries must not reveal the winner. Synthetic UTC instants derive from the declared fixture base and a one-hour map offset. They are invented test inputs, not historical live receipt records.

The runtime returns catalog metadata and only the admitted event prefix. The complete fixture remains a development artifact and is never served as a live/replay API response. `FIXTURE_SHA256` in the loader is computed from the retained bytes for provenance.

`manifest.json` retains the source checksum, declared perspective/availability, and expected decision checkpoints. The checksum protects the retained fixture identity; snapshot hashes separately include only admitted events, so an undisclosed future tail cannot influence the current semantic state.
