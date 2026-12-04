"""Check that the same admitted patch fact drives assessment and timing."""

from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from rift_oracle import assessment, domain


INTENT = {
    "objective": "Prepare the river objective.",
    "win_condition": "Establish river control.",
    "priority": "Set vision before starting.",
    "fallback": "Retain mid control.",
    "required_pick": "C07",
    "flexible_pick": "C21",
    "pick_order": "FIRST",
    "window": "RIVER_09",
}


class PatchDependencyTests(TestCase):
    def test_display_and_action_use_the_same_admitted_time(self):
        state = domain.new_state("patch-checked")
        with patch.dict(assessment.SOURCE["patch"], {"current_ready_ms": 585_125}):
            assessment.assess(state, state["workspace_id"], {"operation": "ASSESS", "intent": INTENT})

        view = state["assessment"]
        self.assertIn("09:45.125", view["patch"]["change"])
        self.assertIn("09:45.125", view["branches"][0]["patch_effect"])
        self.assertNotIn("09:45.125", view["branches"][1]["patch_effect"])
        self.assertEqual(view["patch_id"], domain.current_context(state)["patch_id"])

        for branch_id, expected in (("primary", 585_125), ("substitute", 540_000)):
            selected = deepcopy(state)
            assessment.assess(selected, selected["workspace_id"], {"operation": "SELECT", "branch_id": branch_id})
            self.assertEqual(assessment.window_settings(selected)["earliest_game_ms"], expected)

    def test_inapplicable_patch_fails_before_mutating_the_workspace(self):
        cases = {
            "different_patch": {"to_patch": "fixture-99"},
            "unavailable_at_cutoff": {"available_at": "2027-01-01T00:00:00Z"},
            "invalid_timing": {"current_ready_ms": -1},
        }
        for name, changes in cases.items():
            with self.subTest(case=name), patch.dict(assessment.SOURCE["patch"], changes):
                state = domain.new_state(f"patch-{name}")
                original = deepcopy(state)
                with self.assertRaises(domain.DomainError) as error:
                    assessment.assess(state, state["workspace_id"], {"operation": "ASSESS", "intent": INTENT})
                self.assertEqual(error.exception.code, "SOURCE_UNAVAILABLE")
                self.assertEqual(state, original)
