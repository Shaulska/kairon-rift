"""Public research summaries. Offline evidence is distinct from registry decisions."""
from typing import Literal

from rift_contracts.models import Contract

from .ops_models import GateId, ModelLifecycleStatus, ModelPromotionDecision, ModelRegistryEntry


class ResearchGate(Contract):
    gate_id: GateId
    name: str
    status: Literal["OPEN", "PASS_OFFLINE", "FAIL_OFFLINE", "NOT_REPORTED"]


class ResearchRun(Contract):
    run_id: str
    protocol_id: str
    model_id: str
    lifecycle_status: ModelLifecycleStatus
    serving_admission: Literal["MODEL_NOT_ADMITTED", "M08_MODEL_NOT_ADMITTED", "ADMITTED_FOR_DOMAIN"]
    dataset_scope: str
    split_description: str
    feature_summary: str
    baseline_comparison: str
    calibration_summary: str
    coverage_summary: str
    gate_results: list[ResearchGate]
    limitations: list[str]
    source_audit_doc: str
    rejection_reason: str | None


class ResearchRunsResponse(Contract):
    schema_version: Literal["1.0"] = "1.0"
    runs: list[ResearchRun]
    registry_status: Literal["CONFIGURED", "UNCONFIGURED"]
    registry_models: list[ModelRegistryEntry]
    promotion_decisions: list[ModelPromotionDecision]
