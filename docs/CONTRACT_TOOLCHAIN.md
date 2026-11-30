# Executable Contract Toolchain

**Status:** first executable schema set, version 1.0. Domain admission and transition checks remain server responsibilities.

## Canonical sources

[Core Python models](../contracts/python/rift_contracts/models.py) define DecisionContext, ContextReference, CanonicalEvent, Ruleset, PlanRevision, TimingWindow, Recommendation and ModelResult. They use Pydantic 2.13.4 with strict field validation and forbidden extra fields at every declared object level. The backend imports these models directly. [HTTP models](../backend/rift_oracle/http_models.py) define transport requests and view projections and reuse the canonical core models.

[generate_contracts.py](../scripts/generate_contracts.py) exports deterministic JSON Schema Draft 2020-12 files. [generate-types.mjs](../contracts/generate-types.mjs) uses the pinned `json-schema-to-typescript` 16.0.0 package to derive TypeScript declarations. The committed npm lockfile fixes transitive generator dependencies. Generated declarations live in [contracts.ts](../contracts/generated/contracts.ts) and [http.ts](../contracts/generated/http.ts); handwritten copies of the shared DTOs are not authoritative.

Official tool references: [Pydantic strict validation](https://docs.pydantic.dev/latest/concepts/strict_mode/), [Pydantic schema generation](https://docs.pydantic.dev/latest/concepts/json_schema/) and [json-schema-to-typescript](https://github.com/bcherny/json-schema-to-typescript).

## Regenerate and check

From the repository root, in the configured Python environment:

```bash
npm ci --prefix contracts --ignore-scripts
python scripts/generate_contracts.py
npm run generate --prefix contracts
python scripts/generate_contracts.py --check
npm run check --prefix contracts
python -m unittest discover -s tests/contracts -v
```

The generator deliberately imports `HTTP_CONTRACTS` if the backend transport source exists. It does not import the running API, connect to a database, or start a server. Regenerate both outputs after changing a shared source. The TypeScript output is static type information, not a browser runtime validator. Python remains responsible for semantic validators that JSON Schema cannot fully express, including exact missing-reason coverage, context exclusivity, chronology, probability-mass conservation and lifecycle relationships.

The exported JSON Schema captures structural constraints, enums, numeric bounds, required fields, forbidden additional properties and timestamp formats. Passing structural validation alone does not establish that a particular context reference exists or that a result is admissible. Client code receives server-validated responses and handles explicit conflicts and abstentions.

## Representation decisions

- `DecisionContext.context_missing_reasons` is inside the context. A standalone context and an immutable registered reference therefore retain their missing-value explanations. Every nullable context field requires its own reason when null; reasons for present values are rejected.
- Identifiers are nonempty ASCII identifiers of at most 160 characters. They carry no implied authorization. Context versions use strict integers; booleans and numeric strings are rejected.
- RFC 3339 instants require a time and offset and normalize to UTC with `Z`. Game times are nonnegative integer milliseconds. `TimingWindow.preparation_lead_time` is also milliseconds.
- The current envelope accepts exactly one non-null `context` or `context_ref`. The server must resolve and authorize a reference. Neither a hash nor an apparently valid perspective grants access.
- CanonicalEvent initially supports `CONDITION_OBSERVED`, `ITEM_PURCHASED`, `MAP_STARTED` and `MAP_ENDED` with typed payloads. An unknown event family must be handled explicitly by the adapter rather than admitted through a free-form dictionary. This is a first implementation vocabulary, not a statement about source coverage.
- Synthetic condition observations use a named condition, a known boolean or null, and an explicit missing reason for null. They do not invent a player, coordinate or patch.
- Ruleset supports explicit draft steps, champion universe, disabled champions and independent pick/ban history scopes. Its `CONFIRMED_COMPLETED` history policy is the initial supported policy. Source verification and software validation have separate fields.
- A PROPOSED plan has no activation record. An ACTIVE plan requires one. The server verifies the human actor, expected version, branch ownership and originating context before creating that record.
- Plan-derived, deterministic and model-derived action bases remain distinct. Deterministic options require a rule reference; model-derived options require result references. These fields provide structure, while the server verifies the referenced plan, registered template and model-use gate.
- `NO_RECOMMENDATION` carries null estimate and uncertainty and explicit reasons. An estimate has a discriminated kind, finite numeric values and bounds. Categorical values plus retained truncated mass must sum to one. A numeric confidence claim cannot be inserted as an unknown field.
- `load_json_contract` rejects duplicate JSON keys and nonstandard `NaN`/infinity tokens before model validation. An HTTP adapter must apply equivalent ingress handling; a default JSON decoder may otherwise discard duplicate keys before Pydantic sees them.

## Examples and evidence

[Valid examples](../contracts/fixtures/valid/DecisionContext.json) and the [invalid-case manifest](../contracts/fixtures/invalid/manifest.json) are deliberately synthetic. [build_fixtures.py](../contracts/build_fixtures.py) regenerates their fixed bytes. The examples demonstrate shape and local invariants. Their placeholder context hashes are not claims that a registered runtime object or validated model exists.

The contract suite exercises the eight published roots and eighteen named invalid fixtures. Additional checks cover UTC equivalence, measured zero versus unknown, context exclusivity, rejected nested permission fields, plan activation, strict finite numbers, retained categorical mass, duplicate keys and generated-schema drift. The relevant command output and final integrated result belong in the workflow log. These checks do not establish source-data quality, official tournament legality, model accuracy or coaching benefit.
