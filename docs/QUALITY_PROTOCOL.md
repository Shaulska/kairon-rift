# Candidate verification

Test the same revision through the interfaces staff use. Record test names, representative negative cases, failures fixed, open findings and what was not tested. Compare effective behavior rather than only the presence of a control.

| Decision | Positive control | Negative control |
| --- | --- | --- |
| Choose the five for a map | Coach confirms five eligible players in distinct declared roles | A missing role, unregistered player or historical map edit does not silently alter the draft |
| Prepare a Fearless branch | All five intended slots and provenance arrive in assessment; surviving picks use the selected ruleset | A different source patch is disclosed without transferring patch effects. Blocked champions and stale context cannot be locked or approved |
| Use opponent evidence | Correct opponent, same scope, matching provenance, known at decision time | Later or unrelated evidence is comparison-only and cannot activate an operative plan |
| Carry a between-map adaptation | Confirmed new objective changes the plan, eligible advice and next-draft brief | A proposal alone does not change the next draft, and a lost or expired prerequisite removes permission everywhere |
| Operate as staff | Separate allowed roles can operate their own team through isolated sessions | A role lacking authority cannot mutate or export protected records; another team's data is never visible |
| Recover the service | Restore a test backup and re-open the same approved state | A heartbeat with no accepted evidence must not indicate current data; never reuse a saved actionable window after evidence expires |

For reproducibility, use `scripts/dev.py` and a clean PostgreSQL instance. Run the automated suite with `uv run --locked python scripts/check_all.py` after installing the locked Python and both Node dependency sets. Include a separate browser pass; the project check runs the client build but not the browser.

## Before inviting staff

Run an independent timed practice with realistic but authorized inputs, including a deliberately rejected recommendation and an inter-map roster change. A release candidate is ready for staff rollout only after two independent passes on the same scope find no blockers. The final check is not a guarantee that software has no defects. Keep provider permissions, event clearance, untested browsers, model eligibility, and real coach validation as separate fields.
