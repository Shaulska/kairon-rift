"""Regression checks for Stage 1 evidence and fail-closed inference."""
from pathlib import Path

import pytest

from rift_oracle.domain import digest
from rift_oracle.stage01_model import Stage01Scorer, frozen_context
from rift_oracle.stage01_episode import dragon_count, target_dragon_event


def test_scorer_matches_elo_and_never_returns_research_probability_in_service(tmp_path: Path):
    versions = {"dataset": "grid-example", "features": "pre-draft-v1", "split": "example",
                "model": "elo-k24-v1", "scope": "observer-historical-pre-draft"}
    inputs = {"versions": versions, "rating_difference": 400.0}
    context = frozen_context("example", "map-example", 1, "2026-03-01T08:00:00Z",
                             "2026-02-27T00:00:00Z", digest(inputs))
    weights = tmp_path / "model.json"
    scorer = Stage01Scorer(weights)
    assert scorer.result(context).reason_codes == ["MODEL_WEIGHTS_MISSING"]

    import json
    weights.write_text(json.dumps(inputs | {"context": context.model_dump(mode="json")}))
    assert scorer.research_probability(context) == pytest.approx(10 / 11)
    result = scorer.result(context)
    assert result.status == "NO_RECOMMENDATION" and result.estimate is None
    assert result.reason_codes == ["MODEL_NOT_ADMITTED"]
    unsupported = context.model_copy(update={"game_no": 2})
    assert scorer.result(unsupported).reason_codes == ["MODEL_CONTEXT_UNSUPPORTED"]
    (tmp_path / "model.revoked").touch()
    assert scorer.result(context).reason_codes == ["MODEL_ADMISSION_REVOKED"]
    with pytest.raises(ValueError, match="MODEL_ADMISSION_REVOKED"):
        scorer.research_probability(context)


def test_objective_attribution_is_bound_to_game_team_and_current_clock():
    team = {"id": "a", "objectives": [{"type": "slayDragon", "completionCount": 1}]}
    assert dragon_count(team) == 1
    assert dragon_count({"objectives": []}) is None
    game = {"id": "g", "clock": {"currentSeconds": 577}}
    event = {"type": "player-completed-slayDragon", "actor": {"state": {"teamId": "a"}},
             "seriesState": {"games": [game]}}
    assert target_dragon_event(event, "g", "a", 577)
    assert not target_dragon_event(event, "previous-game", "a", 577)
    assert not target_dragon_event(event, "g", "opponent", 577)
    assert not target_dragon_event(event, "g", "a", 574)
    assert not target_dragon_event({**event, "type": "player-!completed-slayDragon"}, "g", "a", 577)


def test_v3_http_oracle_accepts_late_full_only_for_the_unique_valid_started_game():
    from types import SimpleNamespace
    from scripts.check_stage01_integration import raw_absence_witness
    mark = SimpleNamespace(game="g", teams=("a", "b"), team="a")
    game = {"id": "g", "clock": {"currentSeconds": 760}, "started": True,
            "teams": [{"id": "a", "objectives": []}, {"id": "b", "objectives": []}]}
    def witness(*games):
        return raw_absence_witness([{"includesFullState": True, "seriesState": {"valid": True, "games": games}}],
                                   mark, 760)
    assert witness(game)
    assert not witness(game, game)
    assert not witness(dict(game, started=False))
