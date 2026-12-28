"""Staff copilot transport. Credentials never belong to a request model."""
from typing import Annotated, Literal

from pydantic import AfterValidator, Field, StringConstraints, model_validator

from rift_contracts.models import Contract, Identifier, NonNegativeInt

CopilotProviderId = Literal["openai", "anthropic", "gemini"]


def _safe_model(value: str) -> str:
    if ".." in value or value.lower().startswith(("sk-", "aiza", "bearer")):
        raise ValueError("Invalid model ID.")
    return value


ModelName = Annotated[
    str, StringConstraints(min_length=1, max_length=128, pattern=r"^[a-zA-Z0-9_][a-zA-Z0-9_.-]*$"),
    AfterValidator(_safe_model),
]
MAX_AUDIO = 1536 * 1024


class CopilotProvider(Contract):
    provider: CopilotProviderId
    default_model: ModelName
    suggested_models: list[ModelName]
    supports_stt: bool


class CopilotStatusResponse(Contract):
    demo_enabled: bool
    demo_provider: CopilotProviderId | None
    demo_model: ModelName | None
    demo_daily_limit: NonNegativeInt
    demo_remaining_today: NonNegativeInt
    supported_providers: list[CopilotProvider]
    deterministic_available: Literal[True] = True


class CopilotTestRequest(Contract):
    provider: CopilotProviderId
    model: ModelName | None = None


class CopilotTestResponse(Contract):
    ok: bool
    provider: CopilotProviderId
    model: ModelName
    latency_ms: NonNegativeInt
    supports_stt: bool
    detail: str


class CopilotTranscribeRequest(Contract):
    audio_base64: str = Field(min_length=4, max_length=MAX_AUDIO * 4 // 3)
    mime_type: Literal["audio/webm", "audio/mp4", "audio/ogg", "audio/wav", "audio/mpeg"]
    workspace_id: Identifier | None = None
    provider: CopilotProviderId | None = None
    model: ModelName | None = None
    mode: Literal["byok", "demo"]


class CopilotTranscribeResponse(Contract):
    transcript: str
    provider: CopilotProviderId
    stt_mode: Literal["byok", "demo"]
    duration_ms: NonNegativeInt


class CopilotMessage(Contract):
    role: Literal["user", "assistant"]
    content: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class CopilotChatRequest(Contract):
    messages: list[CopilotMessage] = Field(min_length=1, max_length=12)
    workspace_id: Identifier | None = None
    context_id: Identifier | None = None
    active_view: Identifier | None = None
    mode: Literal["auto", "byok", "demo", "deterministic"] = "auto"
    provider: CopilotProviderId | None = None
    model: ModelName | None = None

    @model_validator(mode="after")
    def last_question(self):
        if self.messages[-1].role != "user":
            raise ValueError("A coach question is required.")
        return self


class CopilotChatResponse(Contract):
    reply: str
    mode_used: Literal["byok", "demo", "deterministic"]
    provider: CopilotProviderId | None
    grounding_status: Literal["VERIFIED", "FALLBACK_DETERMINISTIC"]
    citations: list[str]
    context_id: Identifier | None
    demo_remaining_today: NonNegativeInt
    fallback_reason: str | None
