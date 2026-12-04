# Draft cohort comparison

A coach considering an early mid-lane pick needs to know how often a comparable draft exposed the opposing matchup before the selection. The pinned professional segment supports an inventory of games and source coverage. Its mid-lane blind-pick frequency remains unavailable. The fictional comparison exercises the calculation and independent side and priority filters in [P11 and PA35](PRODUCT_SPECIFICATION.md#p11-meta-and-patches).

## Professional source coverage

Run the local gate with the project toolchain and the existing external GRID starter sample.

```bash
uv run python scripts/compare_draft_cohorts.py grid
```

The command verifies the 13 pinned files. It selects the exact event and stage of series `2953533`, keeps LoL maps from valid sessions marked finished, and counts distinct series/session/game identities. Eight series match the segment. One is present in the pinned feeds. The metadata cutoff is the immutable starter snapshot at `af2355877299e99b27e247951415e6fb5a40fc82`. The table uses the source's own patch labels. An official competitive patch mapping needs separate verification. [Source manifest](../data_sources/grid_starter_sample_v1.json) · [Source admission](GRID_SOURCE_ADMISSION.md)

| Source patch | UTC map dates in 2026 | Valid completed maps | Maps in pinned feeds | Maps with admitted order | Observed picks in those maps |
|---|---|---:|---:|---:|---:|
| 16.10 | May 23–24 | 10 | 5 | 2 | 20 |
| 16.11 | May 30–June 14 | 19 | 0 | 0 | 0 |

The gate reruns the [two-map observer check](SOURCE_BACKED_COACHING.md#coverage-and-admission). At each of its 20 verified picks it checks whether an earlier event for the same map supplied a nonempty player `roles` field. The observed count was zero. A populated field would still require champion/role binding, disclosure timing, perspective and semantic review. Final metadata describes the completed game. Historical receipt and TEAM visibility remain unverified. The real report returns `null` for the MID eligibility and classification denominators, ambiguous and unknown MID counts, coverage and Blind Pick %. A role comparison requires admitted ordered actions and role evidence on both patches.

## Reproduce the synthetic calculation

```bash
uv run python scripts/compare_draft_cohorts.py synthetic
uv run python scripts/compare_draft_cohorts.py synthetic --champion C07 --side RED --priority SECOND
uv run python scripts/compare_draft_cohorts.py synthetic --cutoff 2026-11-27T10:00:00Z
uv run python -m pytest tests/backend/test_draft_cohort_comparison.py -q
```

The fixture declares a single training segment, two stable team IDs, a custom draft drill and a MID role query. The command reports its SHA-256 and takes every pick in the supplied prefixes by default. Each map has a played date and a separate inventory availability time. The cutoff includes maps whose inventory was available at or before it. Total maps, UTC dates and maps with known side/priority describe the map population before actor filters. The pick counts reflect the requested filters. [Fictional fixture](../fixtures/synthetic/draft_cohort_v1.json)

Each action has a slot, action kind, team and champion. First priority belongs to the team making the first observed pick in a continuous draft from slot one. A missing slot leaves affected classifications unknown. A known side is resolved against the two stable teams. Unknown side or priority cannot match a filter on that dimension. Duplicate or reversed slots and repeated champion selections reject the drill. Two fixture maps reuse the same ordered actors and role disclosures while exchanging colors. The later pick by the second team stays blind in both.

Pregame role facts and subsequent updates have fictional draft-order provenance. An update recorded after slot *n* can first inform slot *n + 1*. Conflicting updates at the same cutoff leave the affected role unknown until a later resolution. A confirmed opposing MID in the earlier picks reveals the matchup. An opposing flex that may occupy MID makes it ambiguous. Missing role evidence can leave it unknown. The selecting team's own unresolved MID flex also counts as ambiguous because role membership remains uncertain.

Known other-role picks are excluded. The coverage denominator counts the remaining potentially eligible picks, including unresolved membership. The classifiable denominator contains only confirmed MID picks with a blind or revealed matchup. Blind Pick % is 100 × blind / classifiable. Coverage is 100 × classifiable / potentially eligible. A zero denominator produces `null`. Own-flex picks are a subset of the ambiguous count.

| Synthetic patch at 2026-12-03 00:00 UTC | Blind | Revealed | Ambiguous | Unknown | Blind / classifiable | Classifiable / potentially eligible |
|---|---:|---:|---:|---:|---:|---:|
| fixture-1 | 4 | 2 | 0 | 0 | 4/6 (66.7%) | 6/6 (100%) |
| fixture-2 | 2 | 1 | 3 | 3 | 2/3 (66.7%) | 3/9 (33.3%) |

The identical fictional percentages have different coverage. They test the arithmetic and evidence cutoff. The professional sample provides no basis here to rank a mid-lane pick, infer a patch effect or estimate coach benefit.
