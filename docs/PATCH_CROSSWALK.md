# Reviewed patch crosswalk

Riot's 26.23 notes increased the **rank-one base cooldown of Syndra E from 15 to 17 seconds**. The general Champions section covers the standard Summoner's Rift balance change. The matching Data Dragon files identify champion `Syndra` (key `134`) and spell `SyndraE`. [Official 26.23 notes](https://www.leagueoflegends.com/en-au/news/game-updates/league-of-legends-patch-26-23-notes/) · [Before snapshot](https://ddragon.leagueoflegends.com/cdn/16.22.1/data/en_US/champion/Syndra.json) · [After snapshot](https://ddragon.leagueoflegends.com/cdn/16.23.1/data/en_US/champion/Syndra.json)

| Source | Recorded identity | Reviewed field |
|---|---|---|
| Official notes, en-AU | Label `26.23`, CMS revision `pHSm8AweEFyFTPghG7f3NL`, published November 17, 2026 at 19:00 UTC | Syndra, E, cooldown in the general Champions section |
| Data Dragon, en_US | Embedded build `16.22.1` | Cooldown by rank in seconds: 15, 15, 15, 15, 15 |
| Data Dragon, en_US | Embedded build `16.23.1` | Cooldown by rank in seconds: 17, 16.5, 16, 15.5, 15 |
| Local reviewed record | `riot-26.23-syndra-e-r1-v1`, available December 4, 2026 at 00:16:55 UTC | Public patch, Summoner's Rift. Tournament and stage assignments unknown. |

The versioned receipt records source URLs, observation times, digests, and the reviewed rank-one values. Its cutoff is the first local verification recorded for this change. The lookup uses the exact reviewed pair, with no conversion rule between the public patch label and the Data Dragon build. A different build or notes revision needs its own review. [Pinned receipt](../data_sources/riot_syndra_e_26_23_v1.json)

## Read the evidence

```sh
uv run --frozen python -m rift_oracle.patch_crosswalk \
  --scope PUBLIC_PATCH --official-label 26.23 --source-build 16.23.1 \
  --mode SUMMONERS_RIFT --cutoff 2026-12-04T00:16:55Z
```

A verified lookup returns the source record and a separately labeled fictional plan case. Suppose rank-one E was cast at time zero, with sufficient mana, no haste, reset or other cooldown modifier. A second cast at 16 seconds was ready on the earlier build. The new cooldown still has one second remaining. Keeping vision through an existing ward is feasible in both branches, given the stated ward-duration assumption. The coach decides which action to take. The historical C07 river-setup case uses its original synthetic inputs. [Fictional fixture](../fixtures/synthetic/plan_assessment_v1.json) · [P11](PRODUCT_SPECIFICATION.md#patch-changes-and-applicability)

The C07 fixture SHA-256 is `b019486fedffa252764114b7bb3ee48f9ed49cfb55ed49666d84b08b69e64ae0`. Its supplied regression file retains SHA-256 `1ac90f4e85ba1355c83ddfddfd6a0279d7102a79603edb037a52c80457ea325d`. [C07 regression](../tests/backend/test_patch_dependency.py)

Use `--scope TOURNAMENT_STAGE` to check competition applicability. The optional `--tournament-id` and `--stage-id` identify the requested context. This record has no event assignment. Missing or conflicting label, build, mode, requested notes revision, source provenance, or an early cutoff withholds both the fact and the example from that query. The CLI returns JSON and exits with 0 for `VERIFIED` or 1 for `PENDING`. Saved workspace contexts and historical assessments retain their original patch.

## Reproduce the source check

Fetch the three public files into a local cache. Re-verification requires no credential or match data.

```sh
mkdir -p .local/patch-evidence/26.23
curl -fsS --max-time 30 'https://www.leagueoflegends.com/en-au/news/game-updates/league-of-legends-patch-26-23-notes/' \
  -o .local/patch-evidence/26.23/notes.html
curl -fsS --max-time 30 'https://ddragon.leagueoflegends.com/cdn/16.22.1/data/en_US/champion/Syndra.json' \
  -o .local/patch-evidence/26.23/before.json
curl -fsS --max-time 30 'https://ddragon.leagueoflegends.com/cdn/16.23.1/data/en_US/champion/Syndra.json' \
  -o .local/patch-evidence/26.23/after.json
uv run --frozen python -m rift_oracle.patch_crosswalk \
  --scope PUBLIC_PATCH --official-label 26.23 --source-build 16.23.1 \
  --mode SUMMONERS_RIFT --cutoff 2026-12-04T00:16:55Z \
  --source-files .local/patch-evidence/26.23/notes.html \
                 .local/patch-evidence/26.23/before.json .local/patch-evidence/26.23/after.json
```

The verifier checks the Riot CMS content ID, revision, patch label, URL and SHA-256 of the UTF-8 `patchNotesRichText.richText.body` string. This covers the entire article body across request-specific HTML wrappers. The reviewed note values are manually transcribed. Both Data Dragon checks hash the exact file bytes, validate the embedded build and champion identities, select the matching spell ID and compare every rank's cooldown. A changed publication returns `PENDING` during re-verification; the pinned offline record remains available at its original cutoff. [Lookup and verifier](../backend/rift_oracle/patch_crosswalk.py)
