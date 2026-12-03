# GRID Source Admission

**Project:** Kairon Rift (recorded as Rift Oracle on 2026-11-30, Europe/Kyiv) · **Scope:** source-use boundaries for the first real-data audit.

This is an admission record, not an empirical coverage report. Parsing, chronology, identity, field completeness and capability readiness are assessed separately under [DATA_AUDIT](DATA_AUDIT.md).

## 1. Source and operating basis

| Item | Recorded basis |
|---|---|
| Source | Official Cloud9/GRID hackathon starter repository |
| Pinned commit | `af2355877299e99b27e247951415e6fb5a40fc82` |
| Participant status | OWNER_REPORTED: the owner stated that they registered and received organizer onboarding correspondence |
| Independent eligibility check | NOT_VERIFIED; this document does not establish the owner's eligibility beyond that statement |
| Current working scope | Deterministic local acquisition, audit and adapter development solely for Kairon Rift's hackathon entry |
| Raw-data redistribution | Excluded from this workflow |
| AI account training/retention settings | NOT_VERIFIED; an account or plan label is not evidence of the active settings |
| Empirical dataset coverage | Reported separately; publisher descriptions below are not measured audit results |

The working basis is the owner's registered-participant statement and the source terms applicable to the current contest period. It is not a grant of broader rights or an independent legal determination.

## 2. Terms that govern this work

The pinned [LICENSE.md](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter/blob/af2355877299e99b27e247951415e6fb5a40fc82/LICENSE.md) governs the source:

- **Sections 1–2:** registered, eligible participants may acquire, store, decompress, analyze and transform the data for their hackathon project during the Hackathon Period.
- **Section 3:** redistribution and commercial use are prohibited. Restrictions cover derivatives that contain source content or enable its reconstruction. Models made available outside the project or used after the period are outside the grant.
- **Section 4:** sharing with participating teammates and demonstration to judges are permitted. Submission excerpts must be small and reasonably necessary. AI processing requires provider terms that do not grant publication, redistribution or training rights; available training/retention exclusions must be enabled.
- **Sections 5–7:** original project materials retain their own ownership, while embedded source data remains restricted. Use ends when the license terminates. Copies need not normally be deleted unless requested in writing, but retained copies cannot continue to be used. Proprietary notices must be preserved; no trademark rights are granted.

Future commercial operation or continued use of this dataset, its restricted derivatives or affected models needs a separate applicable license or written permission. The contest grant does not establish that future entitlement.

## 3. Storage, publication and AI boundaries

The source [README](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter/blob/af2355877299e99b27e247951415e6fb5a40fc82/README.md#keep-the-data-out-of-your-project-repo) explicitly applies the no-data-commit rule to private repositories. It permits project code, charts, screenshots and aggregate results while keeping data-containing extracts restricted.

Kairon Rift applies the following handling rules.

1. Keep downloaded feeds, source documentation copies and metadata outside the project repository and outside Library. Refer to the external source directory through a configured path such as `STL_DATA_DIR`.
2. Keep decompressed streams, row-level extracts, normalized records, caches and databases outside version control. A private repository is not a data-sharing exception.
3. Commit original implementation, tests built from independent synthetic inputs, source references/checksums and non-reconstructive aggregate audit results. Do not bundle source records or copied metadata tables.
4. Use deterministic local scripts for source profiling. Raw match and metadata records are excluded from LLM prompts and conversation outputs in this workflow. Agent context may contain code, schema field names and aggregate findings needed for development.
5. Preserve `NOT_VERIFIED` for account training/retention controls until evidence exists. This record does not authorize a later raw-data submission to an AI service or claim that the current plan name satisfies Section 4(c).
6. Inspect the exact staged-file list before publication. Source records remain excluded even if they were renamed or converted to another format.

These are project handling rules within the admitted task. They do not create a new license or substitute for source conditions. Source hashes and acquisition scope belong in the audit manifest; their existence is not asserted here.

## 4. Current contest period

The official [rules](https://cloud9.devpost.com/rules), Section 1, and [schedule](https://cloud9.devpost.com/details/dates) were checked on 2026-11-30.

| Milestone | Official Pacific time | Europe/Kyiv |
|---|---|---|
| Registration/submission opens | 2026-11-17, 11:00 PST | 2026-11-17, 21:00 |
| Submission closes | 2027-01-12, 11:00 PST | 2027-01-12, 21:00 |
| Judging opens | 2027-01-27, 15:00 PST | 2027-01-28, 01:00 |
| Judging closes | 2027-02-03, 15:00 PST | 2027-02-04, 01:00 |
| Winners announced | On or around 2027-02-08, 12:00 PST | On or around 2027-02-08, 22:00 |

The current audit date is within the submission period. The data license defines its period through the end of the hackathon, including judging. This record does not invent a separate precise license-expiry timestamp or infer continuing rights from a retained local copy. Recheck the source terms and official schedule before later use, judging or release.

## 5. Publisher-reported caveats to verify

The pinned [README data caveats](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter/blob/af2355877299e99b27e247951415e6fb5a40fc82/README.md#data-caveats) and [source AGENTS.md](https://github.com/cloud9esports/stl-hackathon-2026-grid-starter/blob/af2355877299e99b27e247951415e6fb5a40fc82/AGENTS.md) identify these audit targets:

- LoL series `2885343` contains two feed sessions; the second is a short invalid fragment. Sequence numbers restart at each feed-session start.
- The publisher reports 18 LoL series ending with `valid: false`. This is a reported count until independently measured against the pinned snapshot.
- Metadata tables derive from final feed states. They are useful for discovery and retrospective labels, but do not establish what was known earlier in a map or series.
- `seriesState` is complete only when `includesFullState` is true. Missing fields in a partial state do not indicate deletion. Reversal events require explicit handling.
- Coverage can have gaps, and a feed can lack a final series-win event. Outcome admission must inspect validity and completeness.
- Source timestamps are described as UTC. `occurredAt` alone does not establish historical receipt time, available-at time or measured delivery latency.

Audit code must confirm each relevant property and retain its checked scope. No publisher caveat, example or inventory total is promoted here to a verified Kairon Rift data result.

## 6. GRID Open Access credentials

The owner keeps the development credential in the private `GRID API` folder under the Kairon Rift project Drive root. Obtain the scoped folder reference from the private executor handoff. Use this credential only for an authorized project task that requires real GRID data. An account already authorized for the credential may provision it into `RIFT_GRID_OPEN_ACCESS_KEY` in the local server process environment. Prefer an already provisioned variable or an approved local secret store. An authorized transfer may supply the value directly to the process without displaying or persisting it.

Keep the credential value out of prompts, chat, tool result text, command arguments, shell history, tracked settings, Git, logs, screenshots, tests, receipts and the workflow journal. Do not share the credential file or change its Drive permissions. If the agent session cannot access the value through an authorized secret path, request local provisioning and continue fictional and historical checks already authorized for that session. Record only access status and permitted aggregate observations.

Use the LoL Loopfeed as the first connection check. A successful test series establishes API access for that test series. A real match requires separate verified series identity, entitlement and readable Series State. See the [local observer runtime](LIVE_CORE.md#141-local-grid-series-state-observer).
