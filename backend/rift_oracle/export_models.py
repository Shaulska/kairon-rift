"""Read-only staff brief contracts."""
from typing import Literal

from rift_contracts.models import Contract, Identifier, NonNegativeInt

ExportFormat = Literal["MARKDOWN", "PRINT_HTML"]


class WorkspaceExportRequest(Contract):
    schema_version: Literal["1.0"] = "1.0"
    format: ExportFormat
    scope: Literal["PLAN", "DECISION_REVIEW", "FULL_BRIEF"]
    perspective_kind: Literal["TEAM", "OBSERVER"] = "TEAM"
    include_monitor: bool = True
    as_of_seconds: NonNegativeInt | None = None
    include_correction: bool = False
    include_raw_payload: bool = False
    include_observer_only_telemetry: bool = False


class WorkspaceExportResponse(Contract):
    schema_version: Literal["1.0"] = "1.0"
    export_id: Identifier
    context_hash: str
    format: ExportFormat
    content: str
