"""ARCHIVAL_SUPERSEDED: legacy kr-grid-01-v1 (elo-k24-v1) context-bound research scorer.

Retained strictly for `/v1/retrospective/map-strength` backward compatibility and
`scripts/check_stage01_integration.py` regression. Superseded by KR-GRID-02
(`M02_L2_cond` shadow draft-range) and KR-GRID-03 (`M01-v3`, awaiting sealed holdout).
Active Stage 2-3 coach workflows must never consume `kr-grid-01-v1`.
"""
from __future__ import annotations

from pathlib import Path
from typing import Literal

from rift_contracts.models import Contract, DecisionContext, FiniteNumber, Identifier, ModelResult

from .domain import context_reference, digest

MODEL = "elo-k24-v1"
FEATURES = "pre-draft-v1"
POLICY = "local-m01-research"
LIFECYCLE_STATUS: Literal["ARCHIVAL_SUPERSEDED"] = "ARCHIVAL_SUPERSEDED"
SUPERSEDED_BY: tuple[str, ...] = ("KR-GRID-02:M02_L2_cond", "KR-GRID-03:M01-v3")


class Versions(Contract):
    dataset: Identifier
    features: Literal["pre-draft-v1"]
    split: Identifier
    model: Literal["elo-k24-v1"]
    scope: Literal["observer-historical-pre-draft"]


class FrozenElo(Contract):
    versions: Versions
    rating_difference: FiniteNumber
    context: DecisionContext


def frozen_context(series, map_id, game_no, as_of, history_cutoff, snapshot_hash, dataset="grid-example"):
    unknown = ("replay_session_id", "patch_id", "cursor_game_ms", "plan_id", "plan_version", "opponent_belief_version")
    return DecisionContext(schema_version="1.0", workspace_id="stage01-local-research", branch_id="registered",
        series_id=series, series_context_id=f"grid-{series}", series_context_version=1, map_id=map_id, game_no=game_no,
        mode="PRE_MATCH", ruleset_id="unverified", state_id="before-series-draft", state_version=0,
        generation_id="registered", snapshot_hash=snapshot_hash, as_of=as_of, history_cutoff=history_cutoff,
        availability_basis="OBSERVER_SOURCE_TIME_EMBARGO", perspective={"kind": "OBSERVER", "team_id": None},
        visibility_scope="LOCAL_RESEARCH", feature_set_version=FEATURES, model_bundle_version=MODEL,
        dataset_version=dataset, policy_id=POLICY, policy_version=1,
        context_missing_reasons={field: "NOT_APPLICABLE" for field in unknown},
        **dict.fromkeys(unknown))


class Stage01Scorer:
    """ARCHIVAL_SUPERSEDED kr-grid-01-v1 scorer (retrospective regression compatibility only)."""

    lifecycle_status: Literal["ARCHIVAL_SUPERSEDED"] = LIFECYCLE_STATUS
    superseded_by: tuple[str, ...] = SUPERSEDED_BY

    def __init__(self, weights: Path | None = None):
        self.weights = weights

    def _resolve(self, context: DecisionContext) -> FrozenElo:
        if self.weights is None:
            raise ValueError("MODEL_WEIGHTS_MISSING")
        try:
            self.weights.with_suffix(".revoked").lstat()
        except FileNotFoundError:
            pass
        except OSError:
            raise ValueError("MODEL_ARTIFACT_INVALID") from None
        else:
            raise ValueError("MODEL_ADMISSION_REVOKED")
        try:
            with self.weights.open("rb") as stream:
                raw = stream.read(32_769)
            if len(raw) > 32_768:
                raise ValueError
            artifact = FrozenElo.model_validate_json(raw)
            inputs = artifact.model_dump(mode="json", exclude={"context"})
            c = artifact.context
            if (c != frozen_context(c.series_id, c.map_id, c.game_no, c.as_of, c.history_cutoff, digest(inputs),
                                    artifact.versions.dataset)
                or abs(artifact.rating_difference) > 10_000):
                raise ValueError
        except FileNotFoundError:
            raise ValueError("MODEL_WEIGHTS_MISSING") from None
        except (OSError, ValueError):
            raise ValueError("MODEL_ARTIFACT_INVALID") from None
        if context != artifact.context:
            raise ValueError("MODEL_CONTEXT_UNSUPPORTED")
        return artifact

    def research_probability(self, context: DecisionContext) -> float:
        artifact = self._resolve(context)
        return 1 / (1 + 10 ** (-artifact.rating_difference / 400))

    def result(self, context: DecisionContext) -> ModelResult:
        try:
            self._resolve(context)
        except ValueError as error:
            reason = str(error)
        else:
            reason = "MODEL_NOT_ADMITTED"
        reference = context_reference(context.model_dump(mode="json"))
        return ModelResult(schema_version="1.0",
            result_id="m01-" + digest([reference, reason, MODEL])[7:],
            request_id="eval-" + reference["immutable_context_id"], synthetic=False,
            model_id="M01", model_version=MODEL, context_ref=reference, status="NO_RECOMMENDATION",
            target="map_win", target_definition_id="map-win-stage01-v1", estimate_kind="PROBABILITY",
            estimate=None, uncertainty=None,
            support={"unit": "series", "n": None, "effective_n": None, "cutoff": None, "coverage": None,
                     "support_groups": [], "missing_reasons": {field: reason for field in
                         ("n", "effective_n", "cutoff", "coverage")}},
            evidence_ids=[], evidence_class=None,
            assumptions=["ARCHIVAL_SUPERSEDED: kr-grid-01-v1 retained for /v1/retrospective/map-strength regression only; excluded from active Stage 2-3 coach workflows."],
            reason_codes=[reason],
            validity={"clock_basis": "CONTEXT", "valid_until": None, "condition": "NOT_ADMITTED",
                      "state_dependency_ids": [], "model_use_gate": "NOT_ADMITTED"})
