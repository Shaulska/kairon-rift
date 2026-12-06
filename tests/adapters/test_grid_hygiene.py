"""Fictional GRID hygiene cases shared by research consumers."""
import pytest

from rift_oracle.adapters.grid.hygiene import (
    RosterIdentity, classify_reversal, is_reversal_event, is_stage_test_account,
    normalize_nickname, stable_id,
)


def test_display_normalization_and_account_rules():
    assert normalize_nickname("  Rift Player  ") == "Rift Player"
    assert normalize_nickname(None) is None and normalize_nickname("  ") is None
    assert is_stage_test_account("123346", None)
    assert is_stage_test_account(None, "  LECTest12 ")
    assert not is_stage_test_account(None, "Contest")
    assert not is_stage_test_account(None, None)
    assert is_stage_test_account("extra", None, denied_ids={"extra"})
    assert stable_id("001") == "001" and stable_id(1) is None


@pytest.mark.parametrize("kind", [
    "series-!started-game", "team-!picked-character", "player-!purchased-item",
    "player-!completed-slayVoidGrub",
])
def test_reversal_links_are_typed_and_never_inferred(kind):
    assert is_reversal_event(kind)
    for value in (42, "42", None, False):
        info = classify_reversal({"type": kind, "revertedEventId": value})
        assert info.base_name == kind.replace("-!", "-")
        assert (type(info.reverted_event_id), info.reverted_event_id) == (
            (type(value), value) if type(value) in (int, str) else (type(None), None))
    assert not is_reversal_event(kind.replace("-!", "-"))
    assert classify_reversal({"type": "player-purchased-item"}) is None


def test_roster_joins_by_ids_and_retains_provenance_and_conflict():
    roster = RosterIdentity()
    roster.observe("blue", "p", "  Sage ", predraft=True)
    roster.observe("blue", "p", "Sage II", predraft=False)
    roster.observe("blue", "other", "  Sage ", predraft=False)
    assert roster.reason("blue", "p") is None
    assert roster.raw_names["p"] == {"  Sage ", "Sage II"}
    assert roster.reason("blue", "other") == "PREDRAFT_IDENTITY_UNOBSERVED"
    roster.observe("red", "p", None, predraft=False)
    assert roster.reason("blue", "p") == "PLAYER_TEAM_CONFLICT"
    roster.observe("blue", "q", "LECTestFiction", predraft=True)
    roster.observe("blue", "q", "Renamed", predraft=False)
    assert roster.reason("blue", "q") == "STAGE_TEST_ACCOUNT"
    assert roster.reason("blue", None) == "MISSING_STABLE_ID"
