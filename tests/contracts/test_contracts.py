"""Contract invariants, wire fixtures, and reproducible schema generation."""
from __future__ import annotations

import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "contracts/python"))
from rift_contracts.models import (
    CORE_CONTRACTS, CategoricalEstimate, DecisionContext, ModelResult,
    PlanRevision, ProbabilityEstimate, load_json_contract,
)


class ContractTests(unittest.TestCase):
    def fixture(self, name: str) -> dict:
        return json.loads((ROOT / f"contracts/fixtures/valid/{name}.json").read_text())

    def test_all_named_valid_fixtures_and_json_schemas(self) -> None:
        for name, model in CORE_CONTRACTS.items():
            with self.subTest(contract=name):
                payload = self.fixture(name)
                parsed = load_json_contract(model, json.dumps(payload))
                schema = json.loads((ROOT / f"contracts/generated/{name}.schema.json").read_text())
                Draft202012Validator.check_schema(schema)
                Draft202012Validator(schema, format_checker=FormatChecker()).validate(payload)
                self.assertEqual(parsed.model_dump(mode="json"), model.model_validate_json(parsed.model_dump_json()).model_dump(mode="json"))

    def test_invalid_fixtures_fail_for_the_intended_reason(self) -> None:
        directory = ROOT / "contracts/fixtures/invalid"
        cases = json.loads((directory / "manifest.json").read_text())
        self.assertGreaterEqual(len(cases), 18)
        for case in cases:
            with self.subTest(case=case["id"]):
                payload = (directory / case["file"]).read_text()
                with self.assertRaises(ValidationError) as caught:
                    load_json_contract(CORE_CONTRACTS[case["contract"]], payload)
                self.assertIn(case["expected_error"], str(caught.exception))

    def test_equivalent_timezones_normalize_to_same_utc(self) -> None:
        original = self.fixture("DecisionContext")
        equivalent = copy.deepcopy(original)
        equivalent["as_of"] = "2026-11-30T14:10:00+02:00"
        equivalent["history_cutoff"] = "2026-11-30T14:00:00+02:00"
        self.assertEqual(DecisionContext.model_validate(original).model_dump(), DecisionContext.model_validate(equivalent).model_dump())

    def test_ruleset_wire_order_requires_nonempty_actors_in_one_addressing_mode(self) -> None:
        payload = self.fixture("Ruleset")
        validator = Draft202012Validator(json.loads((ROOT / "contracts/generated/Ruleset.schema.json").read_text()))
        for order in ([], [{"priority": "FIRST", "kind": "BAN"}, {"team_id": "team-a", "kind": "PICK"}]):
            with self.subTest(order=order):
                self.assertFalse(validator.is_valid({**payload, "draft_order": order}))
        self.assertTrue(validator.is_valid({**payload, "draft_order": [{"kind": "PICK", "priority": "FIRST"}]}))

    def test_zero_is_a_known_value_and_null_requires_reason(self) -> None:
        original = self.fixture("DecisionContext")
        original["cursor_game_ms"] = 0
        self.assertEqual(DecisionContext.model_validate(original).cursor_game_ms, 0)
        original["mode"] = "DRAFT_SIMULATION"
        original["cursor_game_ms"] = None
        with self.assertRaisesRegex(ValidationError, "missing reasons"):
            DecisionContext.model_validate(original)
        original["context_missing_reasons"]["cursor_game_ms"] = "NOT_APPLICABLE"
        self.assertIsNone(DecisionContext.model_validate(original).cursor_game_ms)

    def test_context_cannot_omit_one_plan_identity_field(self) -> None:
        original = self.fixture("DecisionContext")
        original["plan_version"] = None
        original["context_missing_reasons"]["plan_version"] = "NOT_ESTABLISHED"
        with self.assertRaisesRegex(ValidationError, "present or absent together"):
            DecisionContext.model_validate(original)

    def test_unknown_nested_permission_field_is_rejected(self) -> None:
        original = self.fixture("DecisionContext")
        original["perspective"]["is_authorized"] = True
        with self.assertRaisesRegex(ValidationError, "extra_forbidden"):
            DecisionContext.model_validate(original)

    def test_active_plan_requires_activation_record(self) -> None:
        original = self.fixture("PlanRevision")
        original["activation"] = None
        with self.assertRaisesRegex(ValidationError, "human activation"):
            PlanRevision.model_validate(original)

    def test_context_reference_is_not_interpreted_as_authorization(self) -> None:
        original = self.fixture("ModelResult")
        original["context_ref"]["authorized"] = True
        with self.assertRaisesRegex(ValidationError, "extra_forbidden"):
            ModelResult.model_validate(original)

    def test_non_finite_numbers_and_numeric_strings_are_rejected(self) -> None:
        for value in [float("nan"), float("inf"), -float("inf"), 10 ** 400, "0.5", True]:
            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    ProbabilityEstimate.model_validate({"kind": "PROBABILITY", "value": value})

    def test_categorical_distribution_conserves_probability_mass(self) -> None:
        base = {"kind": "CATEGORICAL_DISTRIBUTION", "values": [{"label": "A", "probability": 0.6}, {"label": "OTHER", "probability": 0.3}], "truncated_mass": 0.1}
        self.assertEqual(len(CategoricalEstimate.model_validate(base).values), 2)
        base["truncated_mass"] = 0.2
        with self.assertRaisesRegex(ValidationError, "sum to one"):
            CategoricalEstimate.model_validate(base)

    def test_duplicate_json_keys_are_rejected_recursively(self) -> None:
        payload = json.dumps(self.fixture("DecisionContext"))
        payload = payload.replace('"kind": "TEAM"', '"kind": "TEAM", "kind": "OBSERVER"')
        with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
            load_json_contract(DecisionContext, payload)

    def test_non_standard_json_constants_are_rejected_before_models(self) -> None:
        with self.assertRaisesRegex(ValueError, "non-finite JSON number"):
            load_json_contract(DecisionContext, '{"state_version": NaN}')

    def test_missing_context_and_unadmitted_ok_estimate_are_rejected(self) -> None:
        original = self.fixture("ModelResult")
        original.pop("context_ref")
        with self.assertRaisesRegex(ValidationError, "exactly one"):
            ModelResult.model_validate(original)
        original = self.fixture("ModelResult")
        original["status"] = "OK"
        original["estimate"] = {"kind": "PROBABILITY", "value": 0.5}
        with self.assertRaisesRegex(ValidationError, "unadmitted"):
            ModelResult.model_validate(original)

    def test_ruleset_pool_basis_and_disablements_unverified_caveat(self) -> None:
        from rift_contracts.models import Ruleset
        base = self.fixture("Ruleset")
        self.assertIsNone(Ruleset.model_validate(base).pool_basis)
        self.assertEqual(Ruleset.model_validate(base).pool_basis_caveats, [])
        patch_pool = {**base, "pool_basis": "PATCH_POOL_MINUS_FEARLESS", "pool_basis_caveats": ["DISABLEMENTS_UNVERIFIED"]}
        parsed = Ruleset.model_validate(patch_pool)
        self.assertEqual(parsed.pool_basis, "PATCH_POOL_MINUS_FEARLESS")
        self.assertEqual(parsed.pool_basis_caveats, ["DISABLEMENTS_UNVERIFIED"])
        with self.assertRaisesRegex(ValidationError, "DISABLEMENTS_UNVERIFIED"):
            Ruleset.model_validate({**base, "pool_basis": "PATCH_POOL_MINUS_FEARLESS", "pool_basis_caveats": []})
        with self.assertRaisesRegex(ValidationError, "unique"):
            Ruleset.model_validate({**base, "pool_basis": "PATCH_POOL_MINUS_FEARLESS",
                                    "pool_basis_caveats": ["DISABLEMENTS_UNVERIFIED", "DISABLEMENTS_UNVERIFIED"]})
        official = Ruleset.model_validate({**base, "pool_basis": "OFFICIAL_VERIFIED"})
        self.assertEqual(official.pool_basis, "OFFICIAL_VERIFIED")

    def test_model_result_evidence_basis_enforces_class_compatibility(self) -> None:
        base = self.fixture("ModelResult")
        self.assertIsNone(ModelResult.model_validate(base).evidence_basis)
        proxy_ok = ModelResult.model_validate({**base, "evidence_class": "OBSERVED", "evidence_basis": "OBSERVER_SPATIAL_PROXY"})
        self.assertEqual(proxy_ok.evidence_basis, "OBSERVER_SPATIAL_PROXY")
        model_ok = ModelResult.model_validate({**base, "evidence_class": "MODEL_ESTIMATE", "evidence_basis": "MODEL_ESTIMATE"})
        self.assertEqual(model_ok.evidence_basis, "MODEL_ESTIMATE")
        with self.assertRaisesRegex(ValidationError, "OBSERVER_SPATIAL_PROXY cannot claim CAUSAL_EVIDENCE"):
            ModelResult.model_validate({**base, "evidence_class": "CAUSAL_EVIDENCE", "evidence_basis": "OBSERVER_SPATIAL_PROXY"})
        with self.assertRaisesRegex(ValidationError, "requires evidence_class MODEL_ESTIMATE"):
            ModelResult.model_validate({**base, "evidence_class": "OBSERVED", "evidence_basis": "MODEL_ESTIMATE"})

    def test_generated_schema_files_match_canonical_models(self) -> None:
        result = subprocess.run([sys.executable, str(ROOT / "scripts/generate_contracts.py"), "--check"], cwd=ROOT, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
