# GRID Acquisition, Staging and Structural Audit

**Implementation stage:** E10 source evidence tooling. The coaching application still uses its synthetic fixture. This module does not create canonical gameplay events, import real matches into PostgreSQL, run a historical reducer, train models, or expose a real-data HTTP route.

Use this guide for reproducible acquisition and inspection. Measured findings belong in the [LoL audit report](audits/GRID_LOL_AUDIT_2026_11_30.md); permitted-use and publication boundaries belong in [GRID_SOURCE_ADMISSION](GRID_SOURCE_ADMISSION.md). A successful acquisition or parse does not establish either gameplay eligibility or permission for a new use.

## 1. Implementation map

| Entry point | Responsibility |
|---|---|
| [Pinned sample manifest](../data_sources/grid_starter_sample_v1.json) | Official repository, exact source commit, selected paths, byte lengths, Git blob hashes and SHA-256 digests |
| [fetch_grid_sample.py](../scripts/fetch_grid_sample.py) | Command-line acquisition and verification of the manifest's selected files |
| [process_grid_corpus.py](../scripts/process_grid_corpus.py) | Pinned full LoL acquisition and resumable structural screening outside the checkout |
| [acquire.py](../backend/rift_oracle/adapters/grid/acquire.py) | Bounded download, existing-file verification, external acquisition record and no-clobber publication of verified bytes |
| [envelopes.py](../backend/rift_oracle/adapters/grid/envelopes.py) | Immutable staging records, reader limits, reader statistics and safe error codes |
| [reader.py](../backend/rift_oracle/adapters/grid/reader.py) | Strict, bounded JSONL/Zstandard reader retaining original source fields |
| [audit.py](../backend/rift_oracle/adapters/grid/audit.py) | Metadata inventory, envelope profiling, aggregate reports and resource guards |
| [audit_grid.py](../scripts/audit_grid.py) | Command-line structural audit with external report output |
| [Adapter tests](../tests/adapters/) | Independently fictional metadata, envelopes, compressed streams and mocked acquisition responses |

The package's public reader imports are `GridArchiveReader`, `ReaderLimits`, `ReaderStats`, `StagedEnvelope` and `GridReadError` from `rift_oracle.adapters.grid`. Acquisition and audit functions are imported from their respective modules. They do not depend on a running application server or database.

## 2. Obtain and verify the fixed sample

Run commands from the project root after installing the pinned Python environment:

```bash
uv sync --frozen
uv run python scripts/fetch_grid_sample.py
```

The default source destination is the project directory's sibling `../stl-hackathon-2026-grid-starter`. The default manifest is `data_sources/grid_starter_sample_v1.json`. Both can be specified explicitly:

```bash
uv run python scripts/fetch_grid_sample.py \
  --manifest data_sources/grid_starter_sample_v1.json \
  --destination ../stl-hackathon-2026-grid-starter
```

The committed manifest identifies `cloud9esports/stl-hackathon-2026-grid-starter` at commit `af2355877299e99b27e247951415e6fb5a40fc82`. Its declared selection contains source notices/documentation, the LoL series index, the six metadata tables and three purposively selected LoL archives. This scope is sufficient for the specified structural investigation; it does not acquire or inspect every event archive in the publisher's inventory.

Acquisition performs these checks:

1. Validate the manifest schema, official repository name, complete lowercase commit hash, normalized relative paths, unique entries, declared sizes and digests. `LICENSE.md` must be included and is processed first.
2. Resolve a destination disjoint from the project, rejecting paths inside or containing the project, destination symlinks and symlink targets within the destination tree.
3. Verify an existing file against its declared byte count, Git blob SHA-1 and SHA-256. A matching file is reused; a conflicting file is rejected rather than overwritten.
4. Download missing files only from the official repository's commit-addressed `raw.githubusercontent.com` URL. Redirects are rejected. Each download is checked while streaming to a temporary file, then published atomically without replacing a concurrent file.
5. Maintain `RIFT_ACQUISITION.json` in the external source directory. It records the repository, commit, manifest SHA-256, per-file verification, acquisition/verification times where available, and completion status.

The command exits `0` with a safe aggregate summary after completing the selected manifest. It exits `2` with a stable error code on failure. Previously verified files can remain after a later failure; temporary partial downloads are removed. The external acquisition record distinguishes `IN_PROGRESS`, `INCOMPLETE` and `COMPLETE`. Check the current command's exit status: an old completed record by itself does not prove that a later verification attempt succeeded.

Acquisition limits are at most 64 manifest entries, 8 MiB per file, 64 MiB declared total and 256 KiB for a manifest or acquisition-record JSON document. Network requests use a 30-second timeout. These are bounds for this selected-sample utility, not claims about the publisher's full dataset.

### Source verification versus a caller-provided pin

The acquisition command verifies bytes against the committed manifest. The audit command independently hashes the bytes it reads but accepts `--source-commit` from its caller; it does not authenticate that label against GitHub or automatically consume `RIFT_ACQUISITION.json`.

For a recorded result, retain the successful acquisition verification and compare each audit file hash to the matching manifest entry. Metadata reports contain the SHA-256 of the exact CSV bytes parsed; archive reports contain compressed and, on completion, expanded SHA-256 digests. This separates a reproducible byte-level observation from an unsupported assertion that arbitrary local files came from a particular commit. A replacement manifest is a new source scope requiring its own review.

### Full LoL corpus preflight

Use the sample command first. Keep the existing 13-file sample and its receipt. The full corpus command reads a recursive tree for the pinned commit and reconciles the archive paths with the verified LoL series index and game catalog. Keep the tree, every archive and all checkpoint files outside Git, Drive and iCloud.

```bash
umask 077
stage="../stl-hackathon-2026-grid-starter/kairon-stage01-v016"
mkdir -p "$stage"
curl --fail --silent --show-error --location \
  'https://api.github.com/repos/cloud9esports/stl-hackathon-2026-grid-starter/git/trees/af2355877299e99b27e247951415e6fb5a40fc82?recursive=1' \
  --output "$stage/pinned-github-tree.json"
uv run --frozen python scripts/process_grid_corpus.py acquire --tree "$stage/pinned-github-tree.json" --workers 8
uv run --frozen python scripts/process_grid_corpus.py process --pilot --tree "$stage/pinned-github-tree.json" --workers 1
uv run --frozen python scripts/process_grid_corpus.py process --tree "$stage/pinned-github-tree.json" --workers 4
```

Repeat the relevant command after an interruption. Acquisition checks the expected size and Git blob digest, saves the computed SHA-256, and rechecks all three on later runs. Processing reuses a checkpoint only after verifying current bytes and matching the processor fingerprint. Each reader must reach physical EOF to count as complete. Malformed input, missing feed boundaries and invalid sessions have explicit statuses. `acquisition-summary.json` and `processing-summary.json` contain aggregates; the `integrity/` and `series/` records are for private local use.

The screen counts catalog maps in valid ended sessions, matches between an observed winner and the catalog, maps with an observed game clock, and raw pick/ban events. These are structural coverage checks. Research eligibility requires separate point-in-time validation, legal pools, and the chosen objective's observation horizon. See the [research protocol](RESEARCH_PROTOCOL.md#3-data-readiness-before-modeling).

The optional research group uses a separate Python 3.12 environment. Run `UV_PROJECT_ENVIRONMENT=.local/stage01-research-venv uv sync --frozen --group research` to install from the project lock. The normal runtime and corpus commands use the base environment.

## 3. Run the structural audit

```bash
uv run python scripts/audit_grid.py \
  --source-dir ../stl-hackathon-2026-grid-starter \
  --source-commit af2355877299e99b27e247951415e6fb5a40fc82 \
  --series-id 2953533 \
  --series-id 2885343 \
  --series-id 2754338 \
  --output ../rift_grid_audit_report.json
```

`--series-id` is repeatable. Each selected series must resolve to exactly one index row; its `file` path is relative to the external source root. Selected archive and metadata paths cannot escape that root. The source directory and report destination must resolve outside the project; the report must also remain outside the source directory so that it cannot overwrite source evidence.

The full output is a **private structural diagnostic** containing aggregates, schema paths, taxonomy labels, digests and declared source provenance. It does not serialize complete source rows or event objects, but provider-defined key names and taxonomy labels can themselves contain identifiers or source content. Lexical key masking is not a privacy allowlist. Do not put the whole report into prompts, version control or publication; release only an explicitly reviewed projection of known fields and counts. Raw sources, decompressed streams, detailed extracts and runtime reports remain external under the admission record.

The CLI prints only status, selected-file counts, aggregate envelope/event counts and the deterministic report hash. Report writes use a temporary file in the output directory and atomic replacement. They do not truncate an existing output inode, including a hard link to source bytes; failed replacements preserve the prior output and remove the temporary file.

The metadata inventory processes all supplied metadata CSVs, filtering the six `meta/*.csv` tables by exact `title == "lol"`. The LoL series index uses its directory scope because it has no title column. Archive profiling covers only the explicitly selected files. Whole-metadata results must not be presented as whole-corpus event coverage or a representative sample.

### Completion and failure

| Result | Meaning | CLI exit |
|---|---|---:|
| `COMPLETE_SELECTED_SCOPE` | Every selected archive iterator was exhausted successfully within the declared bounds | 0 |
| `INCOMPLETE_SELECTED_SCOPE` | At least one file stopped early or failed; the written aggregate describes the successfully profiled prefixes | 2 |
| `FAILED` | The requested audit could not produce its aggregate, for example because metadata, arguments or paths were invalid | 2 |

Per-file `COMPLETE_SELECTED_FILE` and `INCOMPLETE_SELECTED_FILE` states retain a `stop_reason` and reader statistics. Successful reading is separate from source anomalies: a completely read file can contain restarted sequences, conflicting IDs, invalid feed fragments or incomplete outcomes. All current results retain `NOT_ADMITTED` for canonical gameplay, historical features and model training.

For a deliberately bounded exploratory prefix:

```bash
uv run python scripts/audit_grid.py \
  --source-dir ../stl-hackathon-2026-grid-starter \
  --source-commit af2355877299e99b27e247951415e6fb5a40fc82 \
  --series-id 2953533 \
  --max-envelopes 100 \
  --output ../rift_grid_prefix_report.json
```

`--max-envelopes` applies per selected archive and deliberately produces incomplete status when reached. It does not establish EOF even if the last yielded envelope happened to be the file's last record. `--max-expanded-mib` changes the per-file expanded-byte bound; its default is 512. Other bounds are configurable through the Python `ReaderLimits` and `AuditLimits` APIs.

## 4. Reader and staging contract

`GridArchiveReader(path, source_commit, source_path, limits=ReaderLimits())` is single-use. `iter_envelopes()` yields immutable `StagedEnvelope` records; exhaust it to establish completion, or close it when stopping early. Fetch `reader.stats` again to observe a later immutable statistics snapshot.

| Staging field | Contract |
|---|---|
| `source_commit` | Caller-supplied complete commit identity; no automatic remote verification in the reader |
| `source_path` | Normalized repository-relative POSIX path |
| `line_number` | One-based original JSONL record locator |
| `raw_sha256` | SHA-256 of the record bytes, excluding its LF or CRLF line delimiter |
| `imported_at` | Current reader import time in UTC; never historical receipt, availability or team visibility time |
| `data` | Original parsed object with recursively read-only mappings and tuples; unknown and missing source fields retained |

`to_dict()` returns an independent mutable deep copy when a consumer needs ordinary dictionaries and lists. No source field is renamed, completed, converted into a canonical game clock or assigned inferred provenance during staging.

The reader snapshots compressed bytes into a bounded temporary spool before yielding records. This prevents later modifications to the original file from changing the byte stream behind already emitted lineage. It validates Zstandard frame boundaries, window limits and stream decoding; incomplete frames cannot silently pass as a complete archive. The temporary spool is closed on completion, failure or iterator close.

JSON parsing rejects duplicate keys at any object depth, invalid UTF-8, empty records, non-object top-level values, nonfinite numbers and malformed JSON. Deep structures that exceed parser/freezing recursion capacity fail explicitly. This is syntax and resource validation; the reader does not require GRID fields such as `events`, validate gameplay values, or infer missing session identity.

`GridReadError` exposes a stable code and optional source line number without embedding payloads or local paths. Reader states include `NOT_STARTED`, `READING`, `COMPLETE`, `CONSUMER_STOPPED` and explicit error codes. Byte counters measure bytes actually read; detecting a byte-limit overrun may read one additional byte. `lines_seen` includes an attempted failing record, and `envelopes_yielded` counts staging objects emitted before a profiler may reject one.

Compressed hashes require a complete bounded compressed-source copy. Expanded hashes require completed decompression and record traversal. Yielding a final-looking record alone is insufficient: completion requires the subsequent EOF read. The audit keeps `profiled_envelopes_n` separate from these reader counters and rejects a whole envelope before changing profile counters when its own resource checks fail.

### Default resource limits

| Scope | Default bound |
|---|---:|
| Compressed archive | 8 MiB per file |
| Expanded archive | 512 MiB per file |
| JSONL record | 16 MiB, excluding the line delimiter |
| Zstandard decoding window | 64 MiB |
| Profiled envelopes | No additional count limit; byte and other resource bounds still apply |
| Profile depth | 32 |
| Normalized field paths | 20,000 |
| Visited JSON nodes | 200,000 per envelope |
| Tracked identity keys | 250,000 per bounded identity collection |
| Metadata file | 64 MiB per CSV |
| Metadata rows | 500,000 per CSV, including rows later excluded by title |

## 5. Observation semantics and report denominators

**Field coverage.** Ordinary field coverage is measured over occurrences of its eligible parent object. For example, money coverage across game-player objects counts appearances in updates, not unique players, maps or possible game seconds. Nested object fields have their own parent denominator. Arrays use `[]` paths. Keys outside the lexical pattern are masked, and their entry counts do not claim a fixed-field absence denominator; matching provider-defined keys may still contain identifiers. Null, zero and absent remain distinct. Depth, node and path limits reject the current envelope atomically.

**Full and partial states.** `includesFullState` counts are reported over event objects. JSON boolean flags accept actual booleans; malformed string values such as `"true"` and `"false"` remain `other`, with their original JSON types visible in coverage. CSV metadata uses its separate literal true/false normalization. A partial `seriesState` omission is not interpreted as a deletion. The profiler inventories observations and a small set of last-observed flags; it is not a reconstructed game state and must not be used as a reducer.

**Time and visibility.** Timestamp profiles report syntax, precision, UTC-normalized range and offset categories. Recognized receipt, ingest, availability and visibility key names are only a field-presence check. A matching name does not establish its semantics; an absent recognized name does not establish that every possible schema encoding was ruled out. Source `occurredAt` and current `imported_at` cannot substitute for historical delivery time.

**Clock.** The checked path is `$.events[].seriesState.games[].clock.currentSeconds`. Its name provides source-level unit evidence; staging preserves its value and numeric type, including negative pregame observations and any fractional values. No clamping to zero or canonical clock-domain conversion occurs.

**Feeds and sequence.** Feed segments are local audit ordinals created by explicit `grid-started-feed` events. They are not verified provider session IDs. Sequence decreases, repeats and gaps describe consecutive integer observations in file order; gaps do not by themselves prove missing events. Last-observed validity/completion flags are reported with their segment or map scope. Observed game IDs can include planned placeholders or invalid fragments.

**IDs and reversals.** Repeated declared IDs are compared using deterministic content hashes; envelope records also retain exact raw-record duplicate counts. Comparisons are within the selected file and do not assert a global provider identity rule. Reversal profiling checks only explicit `revertedEventId` references to prior event IDs inside the currently observed feed segment, distinguishing resolved, unresolved, conflicting and self references. It does not guess targets, roll back state or claim the inverse semantics of an event. Coexisting objective event families are flagged as counting hazards instead of being added into a distinct-objective total.

**Metadata identity.** Roster incidents use `(series_id, session, game_id, player_id)`, and lineup counts use the corresponding series/session/game key. Extra participants are counted without silently dropping rows. The Cloud9 discovery cohort matches case-insensitive token prefix `^Cloud9(?:\s|$)` in a source name or any trimmed semicolon-separated alias, within `title=lol`, then joins candidate source team IDs to games. It also supports a literal single alias or decoded JSON alias list. Whitespace-separated sponsor suffixes are accepted; `Cloud90` and `Cloud9ish` are excluded. This is a retrospective discovery rule, not a point-in-time team, player or lineup crosswalk.

**Deterministic report identity.** `audit_content_hash` is a `sha256:` digest of the report before adding that field, serialized with sorted JSON keys, compact separators, UTF-8 and finite numbers. Source hashes, selection, limits, measured aggregates and audit version participate. Current import/acquisition timestamps and local filesystem paths do not. Equivalent input bytes and configuration produce the same audit report; this hash is an audit artifact identity, not a Kairon Rift `DecisionContext` hash.

## 6. Gates before canonical mapping or application use

The next adapter increment needs an explicit, reviewed mapping for its chosen capability. Follow [DATA_AUDIT](DATA_AUDIT.md), [DATA_ARCHITECTURE](DATA_ARCHITECTURE.md), [API_CONTRACTS](API_CONTRACTS.md) and [LIVE_CORE](LIVE_CORE.md). At minimum:

- Bind permitted processing and release scope to verified source evidence; retain uncertainty about entitlements or later uses instead of inferring them from a successful download.
- Define series, feed-session, map, team and player identities, including restarts, invalid fragments, substitutions and composite keys.
- Separate event time, source publication/receipt evidence, import time and perspective. Select a defensible replay mode where historical availability or team visibility remains unverified.
- Specify full versus partial-state update semantics, ordering, duplicate handling, corrections and explicit reversal behavior. Cover restart boundaries and schema differences with independently fictional regression fixtures.
- Admit outcome labels only after checking source validity, completion and winner evidence. Keep final-state metadata out of earlier as-known-then feature inputs.
- Resolve clock-domain mapping, negative pregame values, units and missingness. Do not fill unsupported prerequisites with zeros or source-wide assumptions.
- Map to executable canonical contracts with lineage, missing reasons and version identity, then test deterministic replay and future-data exclusion before connecting the application.

These gates remain separate from model evaluation and coach-benefit claims. This module supplies inspectable source evidence for that work; the existing synthetic application remains the implemented coaching demonstration.

## 7. Verification commands

```bash
uv run python -m pytest tests/adapters -q
uv run python scripts/check_docs.py
git diff --check
```

Adapter tests use fictional records and mocked network responses. They establish implementation behavior, not real-source coverage. Consult the dated audit report for the actual checked files, hashes, outcomes and limitations. Do not replace the fixed acquisition manifest or enlarge an audited scope without recording the new source identity, limits and evidence.
