"""Team-private historical metadata only."""
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field
from rift_contracts.models import Contract, NonNegativeInt

from .kb_models import KbHorizon
from .soloq_models import PracticeSummary

ScrimFormat = Literal["ROFL_HEADER", "LCU_JSON", "GRID_SCRIM", "ORACLES_ELIXIR_CSV"]
AllySide = Literal["BLUE", "RED"]


class ScrimQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    from_patch: str | None = None
    to_patch: str | None = None


class ScrimImportRequest(Contract):
    source_format: ScrimFormat
    ally_side: AllySide
    opponent_label: str = Field(default="", max_length=160, pattern=r"^[^\x00]*$")
    note: str = Field(default="", max_length=2000, pattern=r"^[^\x00]*$")
    payload: dict[str, Any] | None = None
    rofl_header_base64: str | None = Field(default=None, max_length=87384)


class ScrimCsvImportRequest(Contract):
    csv_text: str = Field(min_length=1, max_length=524288)
    ally_team_name: str = Field(min_length=1, max_length=160, pattern=r"^[^\x00-\x1f\x7f]+$")
    opponent_label: str = Field(default="", max_length=160, pattern=r"^[^\x00]*$")
    note: str = Field(default="", max_length=2000, pattern=r"^[^\x00]*$")
    column_mapping: dict[str, str] | None = None
    preview_only: bool = False


class ScrimCsvQuarantineRow(Contract):
    row_no: int = Field(ge=1)
    game_id: str
    field: str
    reason: str


class ScrimPick(Contract):
    champion_id: str = Field(pattern="^[A-Za-z0-9_]{1,64}$")
    role: Literal["TOP","JUNGLE","MIDDLE","BOTTOM","SUPPORT"] | None


class ScrimScope(Contract):
    source_cohort: Literal["PRIVATE_CLUB_SCRIM"]
    visibility: Literal["TEAM_PRIVATE"]
    live_scrim_telemetry_status: Literal["SCRIM_FEED_NOT_PROVISIONED"]


class ScrimMetadata(ScrimScope):
    scrim_id: str
    owner_team_id: str
    source_format: ScrimFormat
    ally_side: AllySide
    opponent_label: str
    note: str
    patch_id: str
    played_at_utc: str | None
    duration_s: int | None
    outcome: Literal["WIN","LOSS"]
    ally_picks: list[ScrimPick]
    enemy_picks: list[ScrimPick]
    draft_id: str | None = None
    draft_order_known: bool = False
    file_sha256: str
    ingested_by_user_id: str
    author_display_name: str


class ScrimListResponse(ScrimScope):
    team_required: bool
    owner_team_id: str | None
    horizon: KbHorizon
    pick_order_eligible_count: NonNegativeInt = 0
    champion_summary: list[PracticeSummary]
    scrims: list[ScrimMetadata]


class ScrimCsvImportResponse(ScrimScope):
    preview_only: bool
    detected_headers: list[str]
    resolved_mapping: dict[str, str]
    total_games_seen: NonNegativeInt
    imported_count: NonNegativeInt
    duplicate_count: NonNegativeInt
    quarantined_count: NonNegativeInt
    quarantined_rows: list[ScrimCsvQuarantineRow]
    imported_scrims: list[ScrimMetadata]


class ScrimDeleteResponse(ScrimScope):
    scrim_id: str
    deleted: bool
