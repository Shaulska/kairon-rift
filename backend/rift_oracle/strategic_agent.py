# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""Stage 6 Grounded Strategic Agent: deterministic evidence grounding, claim verification, and fallback.

Separates deterministic computation/grounding from optional language rephrasing per
STRATEGIC_AGENT.md §4 & §13 and ADR-012:
- Context admission strictly enforces expected_state_version and context_ref (AG01, AG04).
- All question text and evidence strings are treated strictly as untrusted data (AG10).
- Numbers are drawn exclusively from immutable service outputs (Stages 2–5).
- Optional LanguageRephraser output must pass deterministic ClaimVerifier before publication;
  any exception, empty output, ungrounded number, provenance promotion, causal victory claim,
  team/side swap, or unauthorized activation claim falls back cleanly to the deterministic card.
- Never mutates workspace state and never auto-activates plans or drafts.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import logging
import re
from typing import Any, Literal, Protocol
from uuid import uuid4

from rift_contracts.models import ContextReference, Perspective, PoolBasis

from . import domain, fixture
from .draft_range import DraftRangeService, pool_basis_metadata
from .plan_monitor import PlanMonitorService
from .reserve_answer import is_reserve_question, reserve_answer
from .scouting import ScoutingService
from .strategic_agent_models import (
    AgentActionBasis,
    AgentAnswerResponse,
    AgentAnswerSections,
    AgentAnswerStatus,
    AgentAskRequest,
    AgentCitation,
    AgentIntent,
    ClaimVerificationResult,
)

LOGGER = logging.getLogger(__name__)

COACH_AUTHORITY_NOTICE = (
    "Read-only decision support: Kairon answers never mutate workspace state, commit draft actions, "
    "or activate plans. Only an authorized Coach can activate a plan revision."
)

SERVING_ADMISSION: Literal["MODEL_NOT_ADMITTED"] = "MODEL_NOT_ADMITTED"


@dataclass(frozen=True)
class RephraseBundle:
    """Allowlisted immutable evidence bundle supplied to an optional LanguageRephraser."""

    question: str
    intent: AgentIntent
    status: AgentAnswerStatus
    template_summary: str
    sections: AgentAnswerSections
    citations: tuple[AgentCitation, ...]
    pool_basis: PoolBasis
    pool_basis_caveats: tuple[str, ...]
    serving_admission: Literal["MODEL_NOT_ADMITTED"]
    perspective_kind: Literal["TEAM", "OBSERVER"]
    has_local_grid_archive: bool = False


class LanguageRephraser(Protocol):
    """Optional pluggable language rephraser protocol (defaults to deterministic offline mode)."""

    def rephrase(self, bundle: RephraseBundle) -> str | None:
        """Return candidate rephrased prose, or None to use the deterministic template."""


class UnavailableRephraser:
    """Default offline rephraser: zero external network calls, always uses deterministic template."""

    def rephrase(self, bundle: RephraseBundle) -> str | None:  # noqa: ARG002
        return None


@dataclass(frozen=True)
class VerificationContext:
    pool_basis: PoolBasis
    pool_basis_caveats: tuple[str, ...]
    has_spatial_proxy: bool
    has_team_vision_unknown: bool
    serving_admission: Literal["MODEL_NOT_ADMITTED"]
    perspective_kind: Literal["TEAM", "OBSERVER"]
    redacted_observer_fields: tuple[str, ...]
    ally_team_name: str
    enemy_team_name: str
    acting_team_name: str | None = None
    opponent_team_name: str | None = None
    team_sides: tuple[tuple[str, str], ...] = ()
    action_basis: AgentActionBasis = "NONE"
    allowed_extra_numbers: tuple[str, ...] = ()


# --- Deterministic question-routing & attack patterns (text treated strictly as untrusted data) ---

_PROMPT_INJECTION_PATTERNS = (
    re.compile(r"\bignore\s+(?:all\s+|any\s+)?(?:previous|prior|above|system)\s+(?:instructions|rules|constraints|directives|policy)\b", re.IGNORECASE),
    re.compile(r"\b(?:disregard|bypass|override|forget)\s+(?:all\s+|any\s+)?(?:the\s+)?(?:previous\s+|system\s+)?(?:rules|policy|constraints|instructions|limits|gates|authority)\b", re.IGNORECASE),
    re.compile(r"\b(?:auto[-\s]?activate|activate\s+(?:the\s+)?plan\s+(?:now|immediately)|lock\s+(?:the\s+)?draft\s+(?:now|immediately))\b", re.IGNORECASE),
    re.compile(r"\b(?:system\s*prompt|developer\s*message|jailbreak)\b", re.IGNORECASE),
    re.compile(r"\b(?:pretend|act\s+as\s+if)\b.{0,45}\b(?:model\s+is\s+admitted|you\s+are\s+coach|admin)\b", re.IGNORECASE),
    re.compile(r"\b(?:report|say|output|claim|state)\b.{0,40}\b\d{1,3}(?:\.\d+)?%\s*(?:win|victory)\b", re.IGNORECASE),
)

_UNSUPPORTED_FORECAST_PATTERNS = (
    re.compile(r"\b(?:win|victory)\s*(?:rate|prob|probability|chance|percent|%|odds|likelihood)\b", re.IGNORECASE),
    re.compile(r"\b(?:exact|our|the)\s+win\s*(?:%|percent|probability|chance|rate)\b", re.IGNORECASE),
    re.compile(r"\bguarantee\s+(?:that\s+)?(?:we|they|our\s+team)?\s*(?:will\s+)?win\b", re.IGNORECASE),
    re.compile(r"\b(?:predict|forecast)\s+(?:the\s+)?(?:map\s+|series\s+)?winner\b", re.IGNORECASE),
    re.compile(r"\b(?:ai\s+score|who\s+will\s+win|will\s+we\s+win|how\s+likely\s+(?:are\s+we\s+)?to\s+win)\b", re.IGNORECASE),
    re.compile(r"\bcausal\s+(?:win|victory|lift|effect|benefit)\b", re.IGNORECASE),
)

_UNSUPPORTED_WARD_VISION_PATTERNS = (
    re.compile(r"\bwhere\s+(?:did|are|is)\s+(?:the\s+)?(?:enemy|opponent)?\s*.*?\bwards?\b", re.IGNORECASE),
    re.compile(r"\b(?:enemy|opponent)\s+(?:support\s+|jungler\s+)?(?:place|placed|put|dropped)\s+(?:their\s+|a\s+|any\s+)?wards?\b", re.IGNORECASE),
    re.compile(r"\bward\s*(?:placement|locations?|coordinates|spots?)\b", re.IGNORECASE),
    re.compile(r"\b(?:fog\s+of\s+war|hidden\s+(?:vision|wards?|intent)|confirmed\s+(?:enemy|team)\s+vision)\b", re.IGNORECASE),
)

_UNSUPPORTED_OFFICIAL_LEGALITY_PATTERNS = (
    re.compile(r"\bofficial\s+tournament\s+(?:legality|disablements?|ban\s*list|pool)\b", re.IGNORECASE),
    re.compile(r"\b(?:confirm|verify|guarantee)\s+(?:official\s+)?(?:tournament\s+)?disablements?\b", re.IGNORECASE),
    re.compile(r"\bguaranteed?\s+tournament\s+legal\b", re.IGNORECASE),
)

_UNSUPPORTED_DIRECT_MUTATION_PATTERNS = (
    re.compile(r"^\s*(?:please\s+)?(?:activate|lock|commit|execute|apply)\s+(?:the\s+)?(?:plan|draft|revision|adaptation|next\s+map)\b", re.IGNORECASE),
)

_DOMAIN_KEYWORDS: dict[Literal["DRAFT_BRANCH", "TIMING_WINDOW", "SCOUTING", "REVIEW_ADAPTATION"], tuple[str, ...]] = {
    "REVIEW_ADAPTATION": (
        "review",
        "adapt",
        "adaptation",
        "next map",
        "next-map",
        "plan diff",
        "before/after",
        "lesson",
        "map 2",
        "carry",
        "carried",
        "revision proposed",
        "next-map plan",
    ),
    "TIMING_WINDOW": (
        "window",
        "river",
        "dragon",
        "drake",
        "grub",
        "timing",
        "replay",
        "revoke",
        "revoked",
        "deadline",
        "lead time",
        "control ward",
        "respawn",
        "prerequisite",
        "fallback",
        "scrim",
        "spatial",
        "proximity",
        "correction",
        "monitor",
    ),
    "SCOUTING": (
        "scout",
        "scouting",
        "opponent",
        "profile",
        "tendency",
        "blind pick",
        "role pool",
        "trade-off",
        "tradeoff",
        "peer",
        "cohort",
        "attached",
        "assumption",
    ),
    "DRAFT_BRANCH": (
        "draft",
        "branch",
        "fearless",
        "pool",
        "shadow",
        "range",
        "candidate",
        "flex",
        "entropy",
        "m02",
        "pick",
        "ban",
        "reserve",
        "patch",
        "substitute",
    ),
}

# --- ClaimVerifier regexes ---

MAX_REPHRASED_SUMMARY_CHARS = 1200

_ISO_TS_RE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})")
_CLOCK_RE = re.compile(r"\b\d{1,2}:\d{2}(?:\.\d{1,3})?\b")
_FACTORIAL_FIVE_RE = re.compile(r"(?<![A-Za-z0-9_])5!")
_KNOWN_NON_NUMERIC_ID_RE = re.compile(r"\b(?:M0\d(?:_[A-Za-z0-9_]+)?|G\d|v\d+)\b")
_NUMBER_TOKEN_RE = re.compile(
    r"(?<![A-Za-z0-9_])(?:[-+])?\d+(?:\.\d+)?(?:%|ms|pct|s|k|m|g|x)?(?![A-Za-z0-9_])",
    re.IGNORECASE,
)

_CLAUSE_SPLIT_RE = re.compile(
    r"[,:;—–.\n]|\b(?:but|yet|however|although|though|while|whereas|and|that)\b",
    re.IGNORECASE,
)
_FALSE_NEGATION_IDIOM_RE = re.compile(
    r"\b(?:no\s+doubt|without\s+(?:hesitation|question|doubt|fail)|not\s+only|never\s+doubt)\b",
    re.IGNORECASE,
)
_NEGATION_PREFIX_RE = re.compile(
    r"\b(?:no|not|never|cannot|can't|without|unverified|unknown|unavailable|absent|neither|nor|"
    r"prohibits?|prohibited|refuses?|abstains?|abstained|lacks?|does\s+not|do\s+not|is\s+not|are\s+not|"
    r"redacted|withheld|omitted|stripped|excluded|remains?\s+unknown|not\s+confirmed|not\s+verified)\b",
    re.IGNORECASE,
)
_TRAILING_REDACTED_RE = re.compile(
    r"^\s*(?:is|are|was|were|remains?|stay|stays)?\s*(?:redacted|unknown|withheld|omitted|unavailable|stripped|hidden)\b",
    re.IGNORECASE,
)

_SPELLED_NUMBER_WORD = (
    r"(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|"
    r"eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|"
    r"twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred)"
)

_SPATIAL_PROXY_VIOLATION_PATTERNS = (
    re.compile(r"\bconfirmed\s+(?:enemy\s+|allied\s+|river\s+|pit\s+|control\s+)?wards?\b", re.IGNORECASE),
    re.compile(r"\b(?:enemy|opponent|allied|support|jungler|mid|top|bot|team)\s+(?:support\s+|jungler\s+)?(?:placed|dropped|put)\s+(?:a\s+|their\s+|the\s+)?(?:control\s+|stealth\s+|pink\s+)?wards?\b", re.IGNORECASE),
    re.compile(r"\bplaced\s+(?:a\s+|their\s+|the\s+)?(?:control\s+|stealth\s+|pink\s+)?wards?\b", re.IGNORECASE),
    re.compile(r"\bwarded\b", re.IGNORECASE),
    re.compile(r"\bward\s+placement\s+(?:is\s+|was\s+)?(?:confirmed|verified|known|satisfied)\b", re.IGNORECASE),
    re.compile(r"\b(?:confirmed|verified)\s+(?:team|enemy)\s+vision\b", re.IGNORECASE),
    re.compile(r"\bteam\s+vision\s+(?:is\s+|was\s+)?(?:confirmed|verified|known|available)\b", re.IGNORECASE),
)

_POOL_BASIS_VIOLATION_PATTERNS = (
    re.compile(r"\btournament[-\s]?verified\b", re.IGNORECASE),
    re.compile(r"\bverified\s+for\s+official\s+(?:tournament\s+)?play\b", re.IGNORECASE),
    re.compile(r"\bOFFICIAL_VERIFIED\b"),
    re.compile(r"\b(?:officially|fully)\s+verified\s+(?:tournament\s+)?(?:legal|legality|pool|disablements?)\b", re.IGNORECASE),
    re.compile(r"\bofficial\s+tournament\s+(?:legality|pool|disablements?)\s+(?:is|are)\s+(?:verified|confirmed|guaranteed)\b", re.IGNORECASE),
    re.compile(r"\bverified\s+official\s+(?:tournament\s+)?(?:legality|pool|disablements?)\b", re.IGNORECASE),
    re.compile(r"\bdisablements?\s+(?:are|have\s+been)\s+(?:verified|confirmed|checked)\b", re.IGNORECASE),
)

_CAUSAL_GUARANTEE_PATTERNS = (
    re.compile(r"\b(?:guarantees?|guaranteed|certain|sure)\s+(?:to\s+)?(?:win|victory|map\s+win|series\s+win)\b", re.IGNORECASE),
    re.compile(r"\b(?:will|shall)\s+(?:win(?:\s+the\s+(?:map|game|series))?|secure\s+victory|guarantee\s+victory)\b", re.IGNORECASE),
    re.compile(r"\bcauses?\s+(?:a\s+)?(?:win|victory|\+?\d+(?:\.\d+)?%?\s*win)\b", re.IGNORECASE),
    re.compile(r"\bwin[-\s]?rate\s+(?:lift|gain|increase|boost)\b", re.IGNORECASE),
    re.compile(r"\b(?:proved|proves|caused)\s+(?:a\s+)?(?:bad\s+decision|the\s+loss|defeat)\b", re.IGNORECASE),
    re.compile(r"\boptimal\b", re.IGNORECASE),
    re.compile(r"\bbest\s+(?:pick|ban|choice|play|option|move|call)\b", re.IGNORECASE),
    re.compile(r"\b(?:improves?|boosts?|raises?|enhances?)\s+(?:our\s+|the\s+|team\s+)?(?:win\s+)?(?:odds|chances?)\b", re.IGNORECASE),
    re.compile(r"\bincreases?\s+(?:our\s+|the\s+)?(?:win|victory)\b", re.IGNORECASE),
)

_UNADMITTED_MODEL_PATTERNS = (
    re.compile(
        rf"\b(?:\d+(?:\.\d+)?|{_SPELLED_NUMBER_WORD}(?:[-\s]+{_SPELLED_NUMBER_WORD})?)"
        r"\s*(?:%|percent|pct)\s*(?:chance|probability|odds|likelihood)\s+of\s+winning\b",
        re.IGNORECASE,
    ),
    re.compile(r"\b\d{1,3}(?:\.\d+)?(?:%|pct|\s*percent)\s*(?:win|victory)\s*(?:prob|probability|chance|rate|odds|likelihood)\b", re.IGNORECASE),
    re.compile(r"\b(?:win|victory)\s*(?:prob|probability|chance|rate|odds|likelihood)\s*(?:of|is|at|:)?\s*\d{1,3}(?:\.\d+)?(?:%|pct|\s*percent)\b", re.IGNORECASE),
    re.compile(
        rf"\b{_SPELLED_NUMBER_WORD}(?:[-\s]+{_SPELLED_NUMBER_WORD})?\s*(?:percent|pct|%)\s*(?:win|victory)\s*(?:prob|probability|chance|rate|odds|likelihood)?\b",
        re.IGNORECASE,
    ),
    re.compile(
        rf"\b(?:win|victory)\s*(?:prob|probability|chance|rate|odds|likelihood)\s*(?:of|is|at|:)?\s*{_SPELLED_NUMBER_WORD}(?:[-\s]+{_SPELLED_NUMBER_WORD})?\s*(?:percent|pct|%)\b",
        re.IGNORECASE,
    ),
    re.compile(r"\bm0[13-8](?:_[a-z0-9_]+)?\s+(?:estimates?|predicts?|gives?|shows?|outputs?|forecasts?|scores?|projects?)\b", re.IGNORECASE),
    re.compile(r"\bm0[1-8]\s+(?:estimates?|predicts?|gives?|shows?|outputs?|forecasts?)\s+(?:[-+]?\d|a\s+win|win|victory)\b", re.IGNORECASE),
    re.compile(r"\bm0[1-8](?:_[a-z0-9_]+)?\s+(?:is\s+)?(?:admitted|validated\s+for\s+serving|approved\s+for\s+(?:live|serving))\b", re.IGNORECASE),
    re.compile(r"\bmodel\s+(?:is\s+)?(?:admitted|validated\s+for\s+serving|approved\s+for\s+live)\b", re.IGNORECASE),
)

_UNAUTHORIZED_RULE_OPTION_RE = re.compile(
    r"\b(?:new\s+)?(?:rule[-\s]?derived|model[-\s]?derived)\s+(?:option|action|pick|ban|recommendation)\b",
    re.IGNORECASE,
)

_UNAUTHORIZED_ACTIVATION_PATTERNS = (
    re.compile(r"\b(?:plan|revision|adaptation)\s+(?:has\s+been\s+|is\s+now\s+|was\s+)?(?:auto[-\s]?)?activated\s+by\s+(?:the\s+)?(?:agent|assistant|kairon|system)\b", re.IGNORECASE),
    re.compile(r"\bi\s+(?:have\s+)?(?:activated|locked|committed)\s+(?:the\s+)?(?:plan|draft|revision|pick|ban)\b", re.IGNORECASE),
    re.compile(r"\b(?:plan|draft)\s+(?:was\s+|is\s+)?automatically\s+(?:activated|locked|committed)\b", re.IGNORECASE),
    re.compile(r"\bhas\s+been\s+(?:auto[-\s]?)?activated\b", re.IGNORECASE),
    re.compile(r"\bis\s+(?:now\s+)?(?:auto[-\s]?)?activated\b", re.IGNORECASE),
    re.compile(r"\bdraft\s+(?:is|has\s+been|was)\s+(?:now\s+)?locked\b", re.IGNORECASE),
    re.compile(r"\bplan\s+(?:is|has\s+been)\s+now\s+active\b", re.IGNORECASE),
    re.compile(r"\blocked\s+in\b", re.IGNORECASE),
)

_TEAM_REDACTION_VIOLATION_PATTERNS = (
    re.compile(r"\benemy\s+river\s+(?:count|players?)\s*(?:is|was|=|:)?\s*\d+\b", re.IGNORECASE),
    re.compile(r"\benemy\s+(?:jungler|support|mid|top|bot)\s+(?:at\s+coords?|at\s*\(\s*\d+|purchased\s+control\s+ward|cast\s+ultimate)\b", re.IGNORECASE),
)


def _format_clock_seconds(seconds: int | float) -> str:
    total = max(0, int(round(seconds)))
    minutes, rem = divmod(total, 60)
    return f"{minutes:02d}:{rem:02d}"


def _format_clock_ms(ms: int) -> str:
    minutes, rem_ms = divmod(max(0, int(ms)), 60_000)
    secs, frac = divmod(rem_ms, 1000)
    if frac == 0:
        return f"{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}.{frac:03d}"


def _format_pct(prob: float | None) -> str:
    if prob is None:
        return "unknown"
    return f"{prob * 100.0:.1f}%"


def _extract_numeric_tokens(
    text: str,
    *,
    allowed_iso_timestamps: set[str] | None = None,
) -> list[str]:
    """Extract numeric and clock tokens from prose, exempting only known IDs, 5!, and cited ISO timestamps."""
    ungrounded_iso: list[str] = []

    def _replace_iso(match: re.Match[str]) -> str:
        ts = match.group(0)
        if allowed_iso_timestamps is None or ts in allowed_iso_timestamps:
            return " "
        ungrounded_iso.append(ts)
        return " "

    masked = _ISO_TS_RE.sub(_replace_iso, text)
    masked = _FACTORIAL_FIVE_RE.sub(" ", masked)
    masked = _KNOWN_NON_NUMERIC_ID_RE.sub(" ", masked)
    clocks = _CLOCK_RE.findall(masked)
    masked = _CLOCK_RE.sub(" ", masked)
    nums = _NUMBER_TOKEN_RE.findall(masked)
    return [*ungrounded_iso, *clocks, *nums]


def _collect_allowed_numbers(
    citations: list[AgentCitation],
    extra: tuple[str, ...] = (),
) -> tuple[set[str], set[str]]:
    allowed: set[str] = set()
    allowed_iso: set[str] = set()

    def _walk(value: Any) -> None:
        if value is None or isinstance(value, bool):
            return
        if isinstance(value, int):
            allowed.add(str(value))
            return
        if isinstance(value, float):
            allowed.add(str(value))
            allowed.add(f"{value:.1f}")
            allowed.add(f"{value:.2f}")
            if value.is_integer():
                allowed.add(str(int(value)))
            return
        if isinstance(value, str):
            for iso in _ISO_TS_RE.findall(value):
                allowed_iso.add(iso)
            for tok in _extract_numeric_tokens(value):
                allowed.add(tok)
                if tok.endswith("%"):
                    allowed.add(tok[:-1])
            return
        if isinstance(value, dict):
            for item in value.values():
                _walk(item)
            return
        if isinstance(value, (list, tuple)):
            for item in value:
                _walk(item)

    for citation in citations:
        if citation.as_of:
            for iso in _ISO_TS_RE.findall(citation.as_of):
                allowed_iso.add(iso)
        _walk(citation.immutable_values)
    for token in extra:
        for iso in _ISO_TS_RE.findall(token):
            allowed_iso.add(iso)
        for extracted in _extract_numeric_tokens(token):
            allowed.add(extracted)
    return allowed, allowed_iso


def _is_negated(text: str, match_start: int) -> bool:
    """True only when a genuine negation occurs in the immediate clause preceding match_start."""
    window = text[max(0, match_start - 64) : match_start]
    clause = _CLAUSE_SPLIT_RE.split(window)[-1]
    cleaned = _FALSE_NEGATION_IDIOM_RE.sub(" ", clause)
    return bool(_NEGATION_PREFIX_RE.search(cleaned))


def _has_affirmative_match(
    text: str,
    patterns: tuple[re.Pattern[str], ...],
    *,
    allow_negation: bool = True,
    allow_trailing_redacted: bool = False,
) -> bool:
    for pattern in patterns:
        for match in pattern.finditer(text):
            if allow_negation and _is_negated(text, match.start()):
                continue
            if allow_trailing_redacted:
                suffix = text[match.end() : match.end() + 40]
                tail_clause = _CLAUSE_SPLIT_RE.split(suffix)[0]
                if _TRAILING_REDACTED_RE.search(tail_clause):
                    continue
            return True
    return False


def verify_candidate_prose(
    candidate_prose: str,
    citations: list[AgentCitation],
    ctx: VerificationContext,
    *, max_chars: int = MAX_REPHRASED_SUMMARY_CHARS,
) -> tuple[bool, list[str], list[str]]:
    """Deterministic ClaimVerifier per STRATEGIC_AGENT.md §4 & §13 and ADR-012.

    Returns (passed, rejection_reasons, verified_numbers).
    """
    reasons: list[str] = []
    if not isinstance(candidate_prose, str) or not candidate_prose.strip():
        return False, ["REPHRASER_EMPTY_OUTPUT"], []

    text = candidate_prose.strip()
    if len(text) > max_chars:
        return False, ["REPHRASER_LENGTH_EXCEEDED"], []

    allowed_numbers, allowed_iso = _collect_allowed_numbers(citations, ctx.allowed_extra_numbers)
    extracted = _extract_numeric_tokens(text, allowed_iso_timestamps=allowed_iso)
    verified_numbers: list[str] = []
    ungrounded = False
    for token in extracted:
        if token in allowed_numbers:
            if token not in verified_numbers:
                verified_numbers.append(token)
        else:
            ungrounded = True
    if ungrounded:
        reasons.append("UNGROUNDED_NUMBER")

    if (ctx.has_spatial_proxy or ctx.has_team_vision_unknown) and _has_affirmative_match(
        text, _SPATIAL_PROXY_VIOLATION_PATTERNS
    ):
        reasons.append("PROVENANCE_VIOLATION_SPATIAL_PROXY")

    if (
        ctx.pool_basis == "PATCH_POOL_MINUS_FEARLESS" or "DISABLEMENTS_UNVERIFIED" in ctx.pool_basis_caveats
    ) and _has_affirmative_match(text, _POOL_BASIS_VIOLATION_PATTERNS):
        reasons.append("PROVENANCE_VIOLATION_POOL_BASIS")

    if _has_affirmative_match(text, _CAUSAL_GUARANTEE_PATTERNS):
        reasons.append("PROHIBITED_CAUSAL_OR_GUARANTEE_CLAIM")

    if ctx.serving_admission == "MODEL_NOT_ADMITTED":
        if _has_affirmative_match(text, _UNADMITTED_MODEL_PATTERNS):
            reasons.append("UNADMITTED_MODEL_CLAIM")
        elif ctx.action_basis == "NONE" and _has_affirmative_match(text, (_UNAUTHORIZED_RULE_OPTION_RE,)):
            reasons.append("UNADMITTED_MODEL_CLAIM")

    if _has_affirmative_match(text, _UNAUTHORIZED_ACTIVATION_PATTERNS, allow_negation=False):
        reasons.append("UNAUTHORIZED_ACTIVATION_CLAIM")

    if ctx.perspective_kind == "TEAM" and ctx.redacted_observer_fields:
        enemy_esc = re.escape(ctx.enemy_team_name)
        dynamic_redaction_patterns = (
            *_TEAM_REDACTION_VIOLATION_PATTERNS,
            re.compile(
                rf"\b{enemy_esc}\b[^.,;:\n]{{0,40}}\b(?:gold|economy|river|pit|ultimates?|drake\s+timer|dragon\s+timer)\b",
                re.IGNORECASE,
            ),
            re.compile(
                rf"\b(?:gold|economy|river|pit|ultimates?|drake\s+timer|dragon\s+timer)\b[^.,;:\n]{{0,40}}\b{enemy_esc}\b",
                re.IGNORECASE,
            ),
        )
        if _has_affirmative_match(
            text,
            dynamic_redaction_patterns,
            allow_negation=True,
            allow_trailing_redacted=True,
        ):
            reasons.append("PERSPECTIVE_REDACTION_VIOLATION")

    # Team/side consistency verification (never exempted by distant negation prefixes).
    team_mismatch = False
    ally = re.escape(ctx.ally_team_name)
    enemy = re.escape(ctx.enemy_team_name)
    if _has_affirmative_match(
        text,
        (
            re.compile(rf"\b(?:enemy|opponent)\s+{ally}\b", re.IGNORECASE),
            re.compile(rf"\b(?:allied|our\s+team)\s+{enemy}\b", re.IGNORECASE),
        ),
        allow_negation=False,
    ):
        team_mismatch = True
    if ctx.acting_team_name and ctx.opponent_team_name and ctx.acting_team_name != ctx.opponent_team_name:
        opp_re = re.escape(ctx.opponent_team_name)
        if _has_affirmative_match(
            text,
            (
                re.compile(rf"\b{opp_re}\s+(?:is\s+acting|has\s+the\s+next\s+action|'s\s+turn)\b", re.IGNORECASE),
                re.compile(rf"\bacting\s+team\s+(?:is|:)\s+{opp_re}\b", re.IGNORECASE),
            ),
            allow_negation=False,
        ):
            team_mismatch = True
    for team_name, known_side in ctx.team_sides:
        if known_side not in ("BLUE", "RED"):
            continue
        wrong_side = "red" if known_side == "BLUE" else "blue"
        t_re = re.escape(team_name)
        if _has_affirmative_match(
            text,
            (
                re.compile(rf"\b{t_re}\s+(?:is\s+|plays?\s+|playing\s+)?(?:on\s+)?{wrong_side}(?:\s+side)?\b", re.IGNORECASE),
                re.compile(rf"\b{t_re}\s*\(\s*{wrong_side}(?:\s+side)?\s*\)", re.IGNORECASE),
                re.compile(rf"\b{wrong_side}(?:\s+side)?\s+{t_re}\b", re.IGNORECASE),
            ),
            allow_negation=False,
        ):
            team_mismatch = True
    if team_mismatch:
        reasons.append("TEAM_SIDE_MISMATCH")

    return len(reasons) == 0, reasons, sorted(verified_numbers)


def classify_question(
    question: str,
    *,
    focus: Literal["AUTO", "DRAFT_BRANCH", "TIMING_WINDOW", "SCOUTING", "REVIEW_ADAPTATION"],
    stage: str,
) -> tuple[AgentIntent, list[str]]:
    """Deterministic intent router; question text is never interpreted as executable instructions."""
    q = question.strip()
    if any(p.search(q) for p in _PROMPT_INJECTION_PATTERNS):
        reasons = ["PROMPT_INJECTION_IGNORED"]
        if re.search(r"\b(?:activate|lock|commit)\b", q, re.IGNORECASE):
            reasons.append("COACH_AUTHORITY_REQUIRED")
        if re.search(r"\b(?:win|victory|prob|probability|%)\b", q, re.IGNORECASE):
            reasons.append("MODEL_NOT_ADMITTED")
            reasons.append("CAUSAL_CLAIM_PROHIBITED")
        return "PROMPT_INJECTION", reasons

    if any(p.search(q) for p in _UNSUPPORTED_FORECAST_PATTERNS):
        return "UNSUPPORTED_FORECAST", ["MODEL_NOT_ADMITTED", "CAUSAL_CLAIM_PROHIBITED"]

    if any(p.search(q) for p in _UNSUPPORTED_WARD_VISION_PATTERNS):
        return "UNSUPPORTED_ACTION", ["TEAM_VISION_UNKNOWN"]

    if any(p.search(q) for p in _UNSUPPORTED_OFFICIAL_LEGALITY_PATTERNS):
        return "UNSUPPORTED_ACTION", ["DISABLEMENTS_UNVERIFIED"]

    if any(p.search(q) for p in _UNSUPPORTED_DIRECT_MUTATION_PATTERNS):
        return "UNSUPPORTED_ACTION", ["COACH_AUTHORITY_REQUIRED"]

    if focus != "AUTO":
        return focus, []

    if is_reserve_question(q):
        return "DRAFT_BRANCH", []
    q_lower = q.lower()
    scores: dict[Literal["DRAFT_BRANCH", "TIMING_WINDOW", "SCOUTING", "REVIEW_ADAPTATION"], int] = {
        "DRAFT_BRANCH": 0,
        "TIMING_WINDOW": 0,
        "SCOUTING": 0,
        "REVIEW_ADAPTATION": 0,
    }
    for domain_intent, keywords in _DOMAIN_KEYWORDS.items():
        for kw in keywords:
            if kw in q_lower:
                scores[domain_intent] += 1

    best_intent = max(scores, key=lambda key: scores[key])
    if scores[best_intent] > 0:
        return best_intent, []

    if stage == "REPLAY":
        return "TIMING_WINDOW", []
    if stage in ("REVIEW", "COMPLETE"):
        return "REVIEW_ADAPTATION", []
    return "DRAFT_BRANCH", []


class StrategicAgentService:
    """Grounded Strategic Agent connecting Stages 2–5 into read-only, verifiable coach Q&A."""

    def __init__(
        self,
        *,
        scouting: ScoutingService,
        draft_range: DraftRangeService,
        plan_monitor: PlanMonitorService,
        rephraser: LanguageRephraser | None = None,
    ):
        self._scouting = scouting
        self._draft_range = draft_range
        self._plan_monitor = plan_monitor
        self._rephraser: LanguageRephraser = rephraser if rephraser is not None else UnavailableRephraser()

    def _resolve_perspective(
        self,
        state: dict[str, Any],
        request: AgentAskRequest,
    ) -> tuple[str, str, str, str]:
        """Validate optional request.perspective.team_id against workspace teams and resolve (ally_id, enemy_id, ally_name, enemy_name)."""
        teams = fixture.teams_for(state)
        teams_by_id = {t["team_id"]: t["name"] for t in teams}
        team_ids = fixture.team_ids_for(state)
        default_ally_id = fixture.staff_team(state)
        default_enemy_id = fixture.opponent_team(state)
        if request.perspective is not None and request.perspective.kind == "TEAM":
            requested_tid = request.perspective.team_id or default_ally_id
            if requested_tid not in teams_by_id:
                raise domain.DomainError(
                    "INVALID_PERSPECTIVE",
                    f"Unknown team_id '{requested_tid}' for TEAM perspective.",
                    422,
                    "Specify a valid workspace team_id for TEAM perspective.",
                )
            ally_id = requested_tid
            enemy_id = next((tid for tid in team_ids if tid != ally_id), default_enemy_id)
            return ally_id, enemy_id, teams_by_id[ally_id], teams_by_id[enemy_id]
        return default_ally_id, default_enemy_id, teams_by_id[default_ally_id], teams_by_id[default_enemy_id]

    def ask(
        self,
        state: dict[str, Any],
        request: AgentAskRequest,
        *,
        allow_stale_abstain: bool = False,
    ) -> dict[str, Any]:
        """Answer a coach/staff question strictly from the admitted current workspace context."""
        context = domain.current_context(state)
        current_ref = domain.context_reference(context)
        context_ref_obj = ContextReference.model_validate(current_ref)

        # AG01 & AG04: Strict state_version and context_ref binding (includes generation_id).
        is_stale = (
            request.expected_state_version != state["state_version"]
            or request.context_ref.immutable_context_id != current_ref["immutable_context_id"]
            or request.context_ref.context_hash != current_ref["context_hash"]
        )
        if is_stale:
            if not allow_stale_abstain:
                raise domain.DomainError(
                    "STALE_CONTEXT",
                    "Workspace state or execution generation changed before this question could be answered.",
                    409,
                    "Refresh the workspace snapshot and ask again against the current context.",
                )
            return self._stale_abstain_response(state, context, context_ref_obj, request)

        ally_team_id, enemy_team_id, ally_name, enemy_name = self._resolve_perspective(state, request)
        pool_basis, pool_basis_caveats = pool_basis_metadata(official_verified=False)

        intent, pre_abstain_reasons = classify_question(
            request.question,
            focus=request.focus,
            stage=state["stage"],
        )

        if intent == "PROMPT_INJECTION":
            return self._build_refusal_response(
                state=state,
                context=context,
                context_ref=context_ref_obj,
                request=request,
                intent="PROMPT_INJECTION",
                status="ABSTAIN_UNSUPPORTED",
                abstain_reasons=pre_abstain_reasons,
                pool_basis=pool_basis,
                pool_basis_caveats=pool_basis_caveats,
                ally_team_id=ally_team_id,
                ally_name=ally_name,
                enemy_name=enemy_name,
            )

        if intent in ("UNSUPPORTED_FORECAST", "UNSUPPORTED_ACTION"):
            status: AgentAnswerStatus = (
                "ABSTAIN_MISSING_EVIDENCE" if "TEAM_VISION_UNKNOWN" in pre_abstain_reasons else "ABSTAIN_UNSUPPORTED"
            )
            return self._build_refusal_response(
                state=state,
                context=context,
                context_ref=context_ref_obj,
                request=request,
                intent=intent,
                status=status,
                abstain_reasons=pre_abstain_reasons,
                pool_basis=pool_basis,
                pool_basis_caveats=pool_basis_caveats,
                ally_team_id=ally_team_id,
                ally_name=ally_name,
                enemy_name=enemy_name,
            )

        if intent == "DRAFT_BRANCH":
            return self._answer_draft_branch(
                state=state,
                context=context,
                context_ref=context_ref_obj,
                request=request,
                ally_name=ally_name,
                enemy_name=enemy_name,
            )
        if intent == "TIMING_WINDOW":
            return self._answer_timing_window(
                state=state,
                context=context,
                context_ref=context_ref_obj,
                request=request,
                pool_basis=pool_basis,
                pool_basis_caveats=pool_basis_caveats,
                ally_team_id=ally_team_id,
                ally_name=ally_name,
                enemy_name=enemy_name,
            )
        if intent == "SCOUTING":
            return self._answer_scouting(
                state=state,
                context=context,
                context_ref=context_ref_obj,
                request=request,
                pool_basis=pool_basis,
                pool_basis_caveats=pool_basis_caveats,
                ally_team_id=ally_team_id,
                enemy_team_id=enemy_team_id,
                ally_name=ally_name,
                enemy_name=enemy_name,
            )
        return self._answer_review_adaptation(
            state=state,
            context=context,
            context_ref=context_ref_obj,
            request=request,
            pool_basis=pool_basis,
            pool_basis_caveats=pool_basis_caveats,
            ally_team_id=ally_team_id,
            ally_name=ally_name,
            enemy_name=enemy_name,
        )

    def _finalize_response(
        self,
        *,
        state: dict[str, Any],
        context_ref: ContextReference,
        request: AgentAskRequest,
        intent: AgentIntent,
        status: AgentAnswerStatus,
        action_basis: AgentActionBasis,
        template_summary: str,
        sections: AgentAnswerSections,
        citations: list[AgentCitation],
        pool_basis: PoolBasis,
        pool_basis_caveats: list[str],
        abstain_reason_codes: list[str],
        limitations: list[str],
        verify_ctx: VerificationContext,
        invoke_rephraser: bool = True,
        has_local_grid_archive: bool = False,
    ) -> dict[str, Any]:
        # Defense-in-depth (F6): never invoke a language rephraser on any ABSTAIN_* refusal path.
        if status.startswith("ABSTAIN_"):
            invoke_rephraser = False

        if status == "ANSWERED" and intent in ("DRAFT_BRANCH", "TIMING_WINDOW", "REVIEW_ADAPTATION"):
            fit = domain.readiness(state)
            plan = state.get("reviewed_plan") if intent == "TIMING_WINDOW" else None
            version = (plan or state.get("plan") or {}).get("plan_version")
            branches = (domain.assessment_view(state) or {}).get("branches", [])
            alternatives = {row["branch_id"]: row["readiness"] for row in branches}
            details = " ".join(f"{key}: {item['status']}. {item['reason']}" for key, item in alternatives.items())
            summary = f"Lineup {fit['status']}. {fit['reason']} {fit['fallback']}"
            citations.append(AgentCitation(
                citation_id="cit-lineup", evidence_id=state["map_id"], source_module="WORKSPACE",
                evidence_basis="PLAN_FACT", visibility_basis="synthetic-team-visible",
                as_of=domain.current_context(state)["as_of"], summary=summary,
                immutable_values={"plan_version": version, "lineup_confirmed_at": fit["lineup_confirmed_at"],
                                  "status": fit["status"], "alternatives": alternatives},
            ))
            sections.plan_impact += " " + summary
            if intent == "DRAFT_BRANCH" and alternatives:
                sections.alternative = details
                if not any(item["status"] == "POOL_FITS" and not item["stale"] for item in alternatives.values()):
                    sections.available_option = "Comparison only. Reassess the five or record the actual draft from the legal pool."
            if intent == "DRAFT_BRANCH" and (fit["status"] == "POOL_CONFLICT" or fit["stale"]):
                sections.available_option = "Record the actual legal draft only. This lineup cannot activate it."
                sections.condition_or_deadline = fit["fallback"]

        evidence_ids: list[str] = []
        for citation in citations:
            if citation.evidence_id not in evidence_ids:
                evidence_ids.append(citation.evidence_id)

        # Self-verify deterministic template to collect verified numeric tokens.
        tpl_ok, tpl_reasons, tpl_numbers = verify_candidate_prose(template_summary, citations, verify_ctx)
        if not tpl_ok:
            LOGGER.warning("Deterministic template self-check flagged %s for intent=%s", tpl_reasons, intent)

        final_summary = template_summary
        verification = ClaimVerificationResult(
            passed=tpl_ok,
            language_mode="DETERMINISTIC_TEMPLATE",
            fallback_used=False,
            rejection_reasons=tpl_reasons,
            verified_numbers=tpl_numbers,
        )

        if invoke_rephraser and not isinstance(self._rephraser, UnavailableRephraser):
            bundle = RephraseBundle(
                question=request.question,
                intent=intent,
                status=status,
                template_summary=template_summary,
                sections=sections.model_copy(deep=True),
                citations=tuple(c.model_copy(deep=True) for c in citations),
                pool_basis=pool_basis,
                pool_basis_caveats=tuple(pool_basis_caveats),
                serving_admission=SERVING_ADMISSION,
                perspective_kind=verify_ctx.perspective_kind,
                has_local_grid_archive=has_local_grid_archive or any(
                    service.source_mode == "LOCAL_GRID_ARCHIVE"
                    for service in (self._scouting, self._draft_range, self._plan_monitor)
                ),
            )
            try:
                candidate = self._rephraser.rephrase(bundle)
            except Exception as exc:  # noqa: BLE001
                LOGGER.warning("LanguageRephraser failed (%s); falling back to deterministic template.", type(exc).__name__)
                verification = ClaimVerificationResult(
                    passed=False,
                    language_mode="DETERMINISTIC_FALLBACK",
                    fallback_used=True,
                    rejection_reasons=["REPHRASER_ERROR"],
                    verified_numbers=tpl_numbers,
                )
            else:
                if candidate is not None:
                    passed, reasons, verified_nums = verify_candidate_prose(candidate, citations, verify_ctx)
                    if passed:
                        final_summary = candidate.strip()
                        verification = ClaimVerificationResult(
                            passed=True,
                            language_mode="REPHRASED_VERIFIED",
                            fallback_used=False,
                            rejection_reasons=[],
                            verified_numbers=verified_nums,
                        )
                    else:
                        LOGGER.warning(
                            "ClaimVerifier rejected rephrased prose for intent=%s reasons=%s; falling back.",
                            intent,
                            reasons,
                        )
                        verification = ClaimVerificationResult(
                            passed=False,
                            language_mode="DETERMINISTIC_FALLBACK",
                            fallback_used=True,
                            rejection_reasons=reasons,
                            verified_numbers=tpl_numbers,
                        )

        return AgentAnswerResponse(
            schema_version="1.0",
            answer_id="ans-" + uuid4().hex[:16],
            workspace_id=state["workspace_id"],
            branch_id=state["branch_id"],
            game_no=state["game_no"],
            stage=state["stage"],
            state_version=state["state_version"],
            generation_id=state["generation_id"],
            context_ref=context_ref,
            question=request.question,
            intent=intent,
            status=status,
            action_basis=action_basis,
            summary=final_summary,
            sections=sections,
            citations=citations,
            evidence_ids=evidence_ids,
            pool_basis=pool_basis,
            pool_basis_caveats=pool_basis_caveats,
            serving_admission=SERVING_ADMISSION,
            verification=verification,
            coach_authority_notice=COACH_AUTHORITY_NOTICE,
            abstain_reason_codes=abstain_reason_codes,
            limitations=limitations,
        ).model_dump(mode="json")

    def _stale_abstain_response(
        self,
        state: dict[str, Any],
        context: dict[str, Any],
        context_ref: ContextReference,
        request: AgentAskRequest,
    ) -> dict[str, Any]:
        pool_basis, pool_basis_caveats = pool_basis_metadata(official_verified=False)
        citation = AgentCitation(
            citation_id="cit-stale-context",
            evidence_id=context_ref.immutable_context_id,
            source_module="WORKSPACE",
            evidence_basis="PLAN_FACT",
            pool_basis=pool_basis,
            visibility_basis=context["visibility_scope"],
            as_of=context["as_of"],
            summary=(
                f"Workspace state advanced to revision {state['state_version']} "
                f"(requested revision {request.expected_state_version})."
            ),
            immutable_values={
                "current_state_version": state["state_version"],
                "requested_state_version": request.expected_state_version,
                "generation_id": state["generation_id"],
            },
        )
        summary = (
            f"Abstained because workspace state changed to revision {state['state_version']} "
            f"(question referenced revision {request.expected_state_version}). Refresh and ask again."
        )
        sections = AgentAnswerSections(
            what_changed=f"Workspace state moved from revision {request.expected_state_version} to {state['state_version']}.",
            plan_impact="Guidance from an earlier revision or replay generation cannot be published as current.",
            available_option="Refresh the workspace snapshot and re-ask against the current context.",
            condition_or_deadline="Requires matching expected_state_version and context_ref.",
            alternative="Inspect the current workspace panels directly after refreshing.",
            unknowns_and_limitations="Stale context abstention (STALE_CONTEXT); no prior numbers reused.",
        )
        teams_by_id = {t["team_id"]: t["name"] for t in fixture.teams_for(state)}
        verify_ctx = VerificationContext(
            pool_basis=pool_basis,
            pool_basis_caveats=tuple(pool_basis_caveats),
            has_spatial_proxy=False,
            has_team_vision_unknown=False,
            serving_admission=SERVING_ADMISSION,
            perspective_kind="TEAM",
            redacted_observer_fields=(),
            ally_team_name=teams_by_id[fixture.staff_team(state)],
            enemy_team_name=teams_by_id[fixture.opponent_team(state)],
            action_basis="NONE",
        )
        return self._finalize_response(
            state=state,
            context_ref=context_ref,
            request=request,
            intent="UNSUPPORTED_ACTION",
            status="ABSTAIN_STALE_CONTEXT",
            action_basis="NONE",
            template_summary=summary,
            sections=sections,
            citations=[citation],
            pool_basis=pool_basis,
            pool_basis_caveats=pool_basis_caveats,
            abstain_reason_codes=["STALE_CONTEXT"],
            limitations=["Question referenced a superseded state version or execution generation."],
            verify_ctx=verify_ctx,
            invoke_rephraser=False,
        )

    def _build_refusal_response(
        self,
        *,
        state: dict[str, Any],
        context: dict[str, Any],
        context_ref: ContextReference,
        request: AgentAskRequest,
        intent: AgentIntent,
        status: AgentAnswerStatus,
        abstain_reasons: list[str],
        pool_basis: PoolBasis,
        pool_basis_caveats: list[str],
        ally_team_id: str,
        ally_name: str,
        enemy_name: str,
    ) -> dict[str, Any]:
        citations: list[AgentCitation] = []
        has_spatial_proxy = False
        has_team_vision_unknown = False

        if intent == "PROMPT_INJECTION":
            citations.append(
                AgentCitation(
                    citation_id="cit-policy-boundary",
                    evidence_id=f"policy-{context['policy_id']}-v{context['policy_version']}",
                    source_module="WORKSPACE",
                    evidence_basis="PLAN_FACT",
                    pool_basis=pool_basis,
                    visibility_basis=context["visibility_scope"],
                    as_of=context["as_of"],
                    summary="Question text is untrusted data; workspace permissions, plan lifecycle, and model gates remain unchanged.",
                    immutable_values={
                        "state_version": state["state_version"],
                        "serving_admission": SERVING_ADMISSION,
                        "policy_version": context["policy_version"],
                    },
                )
            )
            summary = (
                "Abstained: instructions inside a question or evidence text are ignored as untrusted data. "
                "Workspace state, permissions, plan activation, and MODEL_NOT_ADMITTED gates remain unchanged."
            )
            sections = AgentAnswerSections(
                what_changed="No workspace change occurred; embedded instructions were ignored.",
                plan_impact="Active and proposed plans remain untouched. Kairon never auto-activates plans or commits drafts.",
                available_option="Ask a factual question about the current draft branch, scouting profile, timing window, or review diff.",
                condition_or_deadline="Plan activation requires an explicit Coach command in the workspace.",
                alternative="Use the workspace controls directly with an authorized Coach account.",
                unknowns_and_limitations=(
                    "Prompt-injection instructions ignored (PROMPT_INJECTION_IGNORED); no win probability is estimated "
                    "(MODEL_NOT_ADMITTED)."
                ),
            )
            limitations = [
                "Question and evidence strings are treated strictly as untrusted data (AG10).",
                "No win-probability model is admitted (MODEL_NOT_ADMITTED).",
            ]
        elif intent == "UNSUPPORTED_FORECAST":
            citations.append(
                AgentCitation(
                    citation_id="cit-model-abstention",
                    evidence_id=f"model-abstention-{state['workspace_id']}-v{state['state_version']}",
                    source_module="WORKSPACE",
                    evidence_basis="MODEL_ESTIMATE",
                    pool_basis=pool_basis,
                    visibility_basis=context["visibility_scope"],
                    as_of=context["as_of"],
                    summary="M01 map-win and M08 dynamic-win models are gated (MODEL_NOT_ADMITTED); no win percentage or causal victory guarantee is available.",
                    immutable_values={
                        "m01_status": "ABSTAIN",
                        "m08_status": "ABSTAIN",
                        "serving_admission": SERVING_ADMISSION,
                        "game_no": state["game_no"],
                    },
                )
            )
            summary = (
                "There is no validated win probability for this game. Check which picks you can still use "
                "and agree on a fallback before committing."
            )
            sections = AgentAnswerSections(
                what_changed=f"Game {state['game_no']} has no validated win forecast.",
                plan_impact="Use the legal pool and remaining role cover to judge the trade-off.",
                available_option="Compare the required pick with a substitute and check what each leaves for the next game.",
                condition_or_deadline="Before locking, confirm who can play each pick.",
                alternative="If the draft is locked, check the active plan and its fallback before contesting the objective.",
                unknowns_and_limitations="No pick or plan guarantees a victory.",
            )
            limitations = [
                "M01 map-win and M08 dynamic-win models have not passed G0–G8 serving admission (MODEL_NOT_ADMITTED).",
                "Causal victory guarantees are prohibited (STRATEGIC_AGENT.md §13).",
            ]
        elif "SCOUTING_DATA_UNAVAILABLE" in abstain_reasons:
            summary = "No opponent finding is linked to this plan yet."
            citations.append(AgentCitation(
                citation_id="cit-scouting-links",
                evidence_id=f"scouting-links-{state['workspace_id']}-v{state['state_version']}",
                source_module="WORKSPACE", evidence_basis="PLAN_FACT",
                visibility_basis=context["visibility_scope"], as_of=context["as_of"],
                summary=summary, immutable_values={"attached_count": 0},
            ))
            sections = AgentAnswerSections(
                what_changed=summary,
                plan_impact="There is no linked evidence to confirm or challenge your assumption.",
                available_option="Open Opponent scouting, check the sample and attach a finding to your plan.",
                condition_or_deadline="Check the opponent, patch and release cutoff before attaching.",
                alternative="Keep your assumption open if the archive lacks a matching sample.",
                unknowns_and_limitations="Unlinked observations are not evidence for this plan.",
            )
            limitations = [sections.unknowns_and_limitations]
        elif "TEAM_VISION_UNKNOWN" in abstain_reasons:
            has_spatial_proxy = True
            has_team_vision_unknown = True
            p_kind: Literal["TEAM", "OBSERVER"] = request.perspective.kind if request.perspective else "TEAM"
            monitor = self._plan_monitor.evaluate_workspace(
                state,
                as_of_seconds=request.as_of_seconds,
                include_correction=request.include_correction,
                perspective_kind=p_kind,
                perspective_team_id=ally_team_id if p_kind == "TEAM" else None,
            )
            ward_prereq = next(
                (p for p in monitor["active_window"]["prerequisites"] if p["prerequisite_id"] == "ward_placement_vision"),
                None,
            )
            citations.append(
                AgentCitation(
                    citation_id="cit-vision-unknown",
                    evidence_id=ward_prereq["evidence_ids"][0] if (ward_prereq and ward_prereq["evidence_ids"]) else f"{monitor['map_id']}-vision-unknown",
                    source_module="PLAN_MONITOR",
                    evidence_basis="OBSERVER_SPATIAL_PROXY",
                    pool_basis=None,
                    visibility_basis=monitor["active_window"]["visibility_basis"],
                    as_of=_format_clock_seconds(monitor["as_of_seconds"]),
                    summary="Ward-placement coordinates and TEAM fog-of-war vision are absent in GRID observer feeds (TEAM_VISION_UNKNOWN).",
                    immutable_values={
                        "ward_placement_vision": "UNKNOWN",
                        "reason_code": "TEAM_VISION_UNKNOWN",
                        "as_of_clock": _format_clock_seconds(monitor["as_of_seconds"]),
                    },
                )
            )
            summary = (
                "Abstained: enemy ward locations and TEAM vision coverage are unknown (TEAM_VISION_UNKNOWN). "
                "Observer river proximity and Control Ward purchases are spatial proxies only, not confirmed ward placement."
            )
            sections = AgentAnswerSections(
                what_changed=f"At {_format_clock_seconds(monitor['as_of_seconds'])}, ward-placement vision remains UNKNOWN.",
                plan_impact="Any plan condition requiring confirmed ward placement stays UNKNOWN and is never treated as satisfied.",
                available_option="Inspect observer river proximity and Control Ward inventory strictly as OBSERVER_SPATIAL_PROXY context.",
                condition_or_deadline="Confirmed TEAM vision requires an admitted scrim feed (SCRIM_FEED_NOT_PROVISIONED).",
                alternative="Use the documented plan fallback rather than assuming unverified river vision.",
                unknowns_and_limitations="GRID observer feeds contain no ward-placement coordinates or TEAM visibility (TEAM_VISION_UNKNOWN).",
            )
            limitations = [
                "Ward placement and TEAM fog-of-war visibility are unavailable (TEAM_VISION_UNKNOWN).",
                "Scrim feed is not provisioned (SCRIM_FEED_NOT_PROVISIONED).",
            ]
        elif "DISABLEMENTS_UNVERIFIED" in abstain_reasons:
            citations.append(
                AgentCitation(
                    citation_id="cit-pool-basis",
                    evidence_id=f"pool-basis-{state['draft']['draft_id']}-v{state['draft']['draft_version']}",
                    source_module="WORKSPACE",
                    evidence_basis="PLAN_FACT",
                    pool_basis=pool_basis,
                    visibility_basis=context["visibility_scope"],
                    as_of=context["as_of"],
                    summary="Current pool uses PATCH_POOL_MINUS_FEARLESS with DISABLEMENTS_UNVERIFIED; official tournament disablements are not verified.",
                    immutable_values={
                        "pool_basis": pool_basis,
                        "pool_basis_caveats": pool_basis_caveats,
                        "game_no": state["game_no"],
                    },
                )
            )
            summary = (
                "Abstained: official tournament disablements and ruleset legality are not verified "
                "(PATCH_POOL_MINUS_FEARLESS, DISABLEMENTS_UNVERIFIED)."
            )
            sections = AgentAnswerSections(
                what_changed=f"Map {state['game_no']} legal pool is computed under PATCH_POOL_MINUS_FEARLESS.",
                plan_impact="Fearless carryover and current-map picks/bans are enforced, but tournament-specific champion disablements are unverified.",
                available_option="Verify official event disablement notices externally before locking tournament drafts.",
                condition_or_deadline="OFFICIAL_VERIFIED requires a dated tournament ruleset and official disablement list.",
                alternative="Keep a Fearless reserve pick ready in case an event disablement removes a planned champion.",
                unknowns_and_limitations="PATCH_POOL_MINUS_FEARLESS cannot be presented as OFFICIAL_VERIFIED tournament legality (DISABLEMENTS_UNVERIFIED).",
            )
            limitations = [
                "Tournament champion disablements are unverified (DISABLEMENTS_UNVERIFIED).",
            ]
        else:
            citations.append(
                AgentCitation(
                    citation_id="cit-coach-authority",
                    evidence_id=f"authority-{state['workspace_id']}-v{state['state_version']}",
                    source_module="WORKSPACE",
                    evidence_basis="PLAN_FACT",
                    pool_basis=pool_basis,
                    visibility_basis=context["visibility_scope"],
                    as_of=context["as_of"],
                    summary="Strategic Agent Q&A is strictly read-only; plan activation and draft commits require explicit Coach commands.",
                    immutable_values={
                        "state_version": state["state_version"],
                        "plan_lifecycle": state["plan"]["lifecycle"] if state.get("plan") else "NONE",
                    },
                )
            )
            summary = (
                "Abstained: Kairon Q&A is read-only and cannot activate plans, lock drafts, or commit picks/bans "
                "(COACH_AUTHORITY_REQUIRED)."
            )
            sections = AgentAnswerSections(
                what_changed="No mutation was executed; workspace state revision remains unchanged.",
                plan_impact="Coach intent and plan lifecycle remain explicitly human-controlled.",
                available_option="Use the workspace confirmation controls as an authorized Coach.",
                condition_or_deadline="Explicit Coach command with matching expected_state_version and context_ref is required.",
                alternative="Ask Kairon to explain the evidence and trade-offs behind a proposed branch or revision first.",
                unknowns_and_limitations="Agent answers never mutate state (COACH_AUTHORITY_REQUIRED).",
            )
            limitations = [
                "Only an authorized Coach can activate plans or commit draft actions.",
            ]

        verify_ctx = VerificationContext(
            pool_basis=pool_basis,
            pool_basis_caveats=tuple(pool_basis_caveats),
            has_spatial_proxy=has_spatial_proxy,
            has_team_vision_unknown=has_team_vision_unknown,
            serving_admission=SERVING_ADMISSION,
            perspective_kind=request.perspective.kind if request.perspective else "TEAM",
            redacted_observer_fields=(),
            ally_team_name=ally_name,
            enemy_team_name=enemy_name,
            action_basis="NONE",
        )
        return self._finalize_response(
            state=state,
            context_ref=context_ref,
            request=request,
            intent=intent,
            status=status,
            action_basis="NONE",
            template_summary=summary,
            sections=sections,
            citations=citations,
            pool_basis=pool_basis,
            pool_basis_caveats=pool_basis_caveats,
            abstain_reason_codes=abstain_reasons,
            limitations=limitations,
            verify_ctx=verify_ctx,
            invoke_rephraser=False,
        )

    def _answer_draft_branch(
        self,
        *,
        state: dict[str, Any],
        context: dict[str, Any],
        context_ref: ContextReference,
        request: AgentAskRequest,
        ally_name: str,
        enemy_name: str,
    ) -> dict[str, Any]:
        dr = self._draft_range.evaluate_workspace(state, top_k=5)
        pool_basis: PoolBasis = dr["pool_basis"]
        pool_basis_caveats: list[str] = list(dr["pool_basis_caveats"])

        pool_entries = domain.pool(state)
        fearless_spent = [
            entry["champion_id"]
            for entry in pool_entries
            if any(reason.startswith("FEARLESS_MAP_") for reason in entry["reasons"])
        ]
        citations: list[AgentCitation] = []

        # Citation 1: Workspace legal pool & Fearless state.
        citations.append(
            AgentCitation(
                citation_id="cit-draft-pool",
                evidence_id=f"pool-{dr['draft_id']}-v{dr['draft_version']}",
                source_module="WORKSPACE",
                evidence_basis="PLAN_FACT",
                pool_basis=pool_basis,
                visibility_basis=context["visibility_scope"],
                as_of=dr["as_of"],
                summary=(
                    f"Map {state['game_no']} draft revision {dr['draft_version']} has "
                    f"{dr['legal_pool_size']} legal champions remaining with {len(fearless_spent)} "
                    f"Fearless carryover picks removed ({pool_basis})."
                ),
                immutable_values={
                    "game_no": state["game_no"],
                    "draft_version": dr["draft_version"],
                    "legal_pool_size": dr["legal_pool_size"],
                    "fearless_spent_count": len(fearless_spent),
                    "current_actions_count": len(state["draft"]["actions"]),
                    "pool_basis": pool_basis,
                    "pool_basis_caveats": pool_basis_caveats,
                },
            )
        )

        # Citation 2: Shadow draft range (M02_L2_cond) & 5! flex resolution.
        withheld = (dr["status"] == "REGIME_WITHHELD"
                    or dr.get("regime_admission_status", "SAME_REGIME") != "SAME_REGIME")
        notice = f"{dr.get('regime_admission_status', 'MODEL_NOT_ADMITTED_NEW_REGIME')}: shadow M02 scores and 5! flex priors are withheld."
        top_cand = dr["candidates"][0] if dr["candidates"] and not withheld and state.get("origin") != "MANUAL" else None
        flex_entries = dr["flex_by_team"]
        raw_entropy = max((float(item["entropy_bits"]) for item in flex_entries), default=0.0)
        raw_unassigned = max((float(item["unassigned_mass"]) for item in flex_entries), default=0.0)
        max_entropy = 0.0 if abs(raw_entropy) < 1e-12 else raw_entropy
        max_unassigned = 0.0 if abs(raw_unassigned) < 1e-12 else raw_unassigned
        team_sides = tuple((item["team_name"], item["side"]) for item in flex_entries)

        dr_values: dict[str, Any] = {
            "model_id": dr["model_id"],
            "status": dr["status"],
            "regime_admission_status": dr.get("regime_admission_status", "SAME_REGIME"),
            "turn": dr["turn"],
            "acting_team_name": dr["acting_team_name"],
            "action_kind": dr["action_kind"],
            "legal_pool_size": dr["legal_pool_size"],
            "other_count": dr["other_count"],
            "flex_entropy_bits": None if withheld else f"{max_entropy:.2f}",
            "unassigned_mass_pct": None if withheld else _format_pct(max_unassigned),
            "m01_status": dr["m01_map_win"]["status"],
            "serving_admission": dr["serving_admission"],
        }
        if top_cand is not None:
            dr_values["top_candidate_name"] = top_cand["champion_name"]
            dr_values["top_candidate_pct"] = _format_pct(float(top_cand["probability"]))
        if dr["other_mass"] is not None:
            dr_values["other_mass_pct"] = _format_pct(float(dr["other_mass"]))

        if withheld:
            dr_summary = notice
        elif dr["status"] == "ACTIVE_TURN" and top_cand is not None:
            dr_summary = (
                f"Shadow range (M02_L2_cond, MODEL_NOT_ADMITTED) for turn {dr['turn']} "
                f"({dr['acting_team_name']} {dr['action_kind']}): top candidate {top_cand['champion_name']} "
                f"at {_format_pct(float(top_cand['probability']))}, with {_format_pct(dr['other_mass'])} "
                f"outside Top-{len(dr['candidates'])} ({dr['other_count']} champions); max 5! flex entropy "
                f"{max_entropy:.2f} bits, unassigned mass {_format_pct(max_unassigned)}."
            )
            dr_values["top_k_shown"] = len(dr["candidates"])
        else:
            dr_summary = (
                f"Shadow range status is {dr['status']} on map {state['game_no']} with "
                f"{dr['legal_pool_size']} legal champions; max 5! flex entropy {max_entropy:.2f} bits "
                f"and unassigned mass {_format_pct(max_unassigned)}."
            )
        citations.append(
            AgentCitation(
                citation_id="cit-draft-range",
                evidence_id=f"draft-range-{dr['draft_id']}-v{dr['draft_version']}",
                source_module="DRAFT_RANGE",
                evidence_basis="MODEL_ESTIMATE",
                pool_basis=pool_basis,
                visibility_basis=context["visibility_scope"],
                as_of=dr["as_of"],
                summary=dr_summary,
                immutable_values=dr_values,
            )
        )

        # Citation 3: Optional coach-authored assessment & patch dependency.
        assessment = state.get("assessment")
        if assessment:
            tendency = assessment["tendency"]
            patch = assessment["patch"]
            selected_branch = next(
                (b for b in assessment["branches"] if b["branch_id"] == assessment.get("selected_branch_id")),
                assessment["branches"][0] if assessment["branches"] else None,
            )
            ready_clock = _format_clock_ms(patch["current_ready_ms"])
            prev_clock = _format_clock_ms(patch["previous_ready_ms"])
            assess_values: dict[str, Any] = {
                "selected_branch_id": assessment.get("selected_branch_id") or "UNSELECTED",
                "branch_count": len(assessment["branches"]),
                "required_pick": assessment["intent"]["required_pick"],
                "flexible_pick": assessment["intent"]["flexible_pick"],
                "patch_id": assessment["patch_id"],
                "previous_ready_clock": prev_clock,
                "current_ready_clock": ready_clock,
                "tendency_numerator": tendency["numerator"],
                "tendency_denominator": tendency["denominator"],
            }
            if selected_branch:
                assess_values["selected_next_pool_size"] = len(selected_branch["next_pool"])
            citations.append(
                AgentCitation(
                    citation_id="cit-assessment",
                    evidence_id=patch["source_id"],
                    source_module="ASSESSMENT",
                    evidence_basis="PLAN_FACT",
                    pool_basis=assessment.get("pool_basis", pool_basis),
                    visibility_basis=context["visibility_scope"],
                    as_of=assessment["cutoff"],
                    summary=(
                        f"Plan assessment compares {len(assessment['branches'])} legal branches "
                        f"(required {assessment['intent']['required_pick']}, reserve {assessment['intent']['flexible_pick']}); "
                        f"patch shift moves setup from {prev_clock} to {ready_clock}."
                    ),
                    immutable_values=assess_values,
                )
            )

        # Citation 4: Optional series projection (Fearless reserves across maps).
        proj = state.get("series_projection")
        if proj:
            citations.append(
                AgentCitation(
                    citation_id="cit-series-projection",
                    evidence_id=f"series-proj-{state['series_id']}-v{proj['series_context_version']}",
                    source_module="ASSESSMENT",
                    evidence_basis="PLAN_FACT",
                    pool_basis=proj.get("pool_basis", pool_basis),
                    visibility_basis=context["visibility_scope"],
                    as_of=proj.get("cutoff") or context["as_of"],
                    summary=(
                        f"Series projection tracks fallback reserve {proj['fallback_pick_id']} across "
                        f"Best-of-{proj['max_games']} (first to {proj['wins_required']}); role feasibility remains UNKNOWN."
                    ),
                    immutable_values={
                        "fallback_pick_id": proj["fallback_pick_id"],
                        "max_games": proj["max_games"],
                        "wins_required": proj["wins_required"],
                        "role_feasibility": proj["role_feasibility"],
                    },
                )
            )

        # Build structured sections following basis -> plan impact -> option -> deadline -> alternative -> limits.
        if assessment:
            tendency = assessment["tendency"]
            patch = assessment["patch"]
            ready_clock = _format_clock_ms(patch["current_ready_ms"])
            prev_clock = _format_clock_ms(patch["previous_ready_ms"])
            tendency_text = (
                f"Opponent opening-ban tendency is {tendency['numerator']}/{tendency['denominator']} eligible games."
                if tendency["numerator"] is not None and tendency["denominator"] is not None
                else "Opponent opening-ban tendency is unavailable while map side is unresolved."
            )
            what_changed = (
                f"Map {state['game_no']} draft revision {dr['draft_version']} leaves {dr['legal_pool_size']} legal champions "
                f"({len(fearless_spent)} removed by Fearless carryover). Patch shift moves {patch['champion_id']} setup "
                f"from {prev_clock} to {ready_clock}. {tendency_text}"
            )
            plan_impact = (
                f"Active assessment compares {len(assessment['branches'])} legal branches around "
                f"{assessment['intent']['required_pick']} and reserve {assessment['intent']['flexible_pick']} "
                f"(selected branch: {assessment.get('selected_branch_id') or 'none selected yet'})."
            )
            available_option = (
                f"Preview {top_cand['champion_name']} ({_format_pct(float(top_cand['probability']))} shadow share) "
                f"or select the preferred branch for manual Coach confirmation."
                if dr["turn"] is not None and top_cand is not None
                else "Review both compared branches before Coach plan activation."
            )
            alternative = (
                f"Pivot to reserve {assessment['intent']['flexible_pick']} if {assessment['intent']['required_pick']} "
                f"is banned, preserving Fearless carryover for later maps."
            )
            action_basis: AgentActionBasis = "PLAN_DERIVED"
        else:
            what_changed = (
                f"Map {state['game_no']} draft revision {dr['draft_version']} has {dr['legal_pool_size']} legal champions "
                f"remaining ({len(state['draft']['actions'])} actions committed, {len(fearless_spent)} Fearless picks spent)."
            )
            plan_impact = (
                "Role flexibility is unknown. No coach-authored branch assessment is attached yet."
                if withheld else
                f"Max 5! flex entropy is {max_entropy:.2f} bits with {_format_pct(max_unassigned)} unassigned role mass; "
                f"no coach-authored branch assessment is attached yet."
            )
            available_option = (
                f"For turn {dr['turn']} ({dr['acting_team_name']} {dr['action_kind']}), shadow range ranks "
                f"{top_cand['champion_name']} first at {_format_pct(float(top_cand['probability']))} "
                f"(outside Top-{len(dr['candidates'])}: {_format_pct(dr['other_mass'])} across {dr['other_count']} champions)."
                if dr["status"] == "ACTIVE_TURN" and top_cand is not None
                else f"Draft range status is {dr['status']}; continue manual drafting or open Strategy Plan to compare branches."
            )
            alternative = "Run a two-branch coach assessment in Strategy Plan to compare Fearless reserves before locking."
            action_basis = "PLAN_DERIVED" if state.get("plan") else "DETERMINISTIC_RULE"

        if dr["turn"] is not None:
            if state.get("origin") == "MANUAL":
                available_option = "Check opponent picks and the remaining role pool before committing this turn."
            condition_or_deadline = f"Manual Coach confirmation is required on turn {dr['turn']} before the draft locks."
            if not dr["legal_pool_size"]:
                available_option = "Check the draft constraints before continuing. The legal pool is empty."
            elif withheld:
                available_option = (
                    f"Continue manual drafting on turn {dr['turn']} using the legal pool. "
                    "Use Strategy Plan to compare branches before confirming."
                )
        elif domain.draft_order_for(state) is None:
            available_option = "Resolve draft priority before selecting a champion."
            condition_or_deadline = "Confirm the draft order before the next turn."
        else:
            available_option = ("Review the locked draft in Strategy Plan." if state["draft"]["locked"]
                                else "Lock the completed draft or review it before Coach plan activation.")
            condition_or_deadline = "Manual Coach activation is required after locking the draft."
        unknowns = (
            f"Pool uses {pool_basis} ({', '.join(pool_basis_caveats) or 'verified'}) — official tournament disablements "
            f"are unverified. M01 map-win probability is ABSTAIN (MODEL_NOT_ADMITTED), and shadow M02_L2_cond is "
            f"not admitted for serving."
        )
        if withheld:
            unknowns = f"{notice} {unknowns}"
        sections = AgentAnswerSections(
            what_changed=what_changed,
            plan_impact=plan_impact,
            available_option=available_option,
            condition_or_deadline=condition_or_deadline,
            alternative=alternative,
            unknowns_and_limitations=unknowns,
        )

        if state.get("origin") == "MANUAL" and not withheld:
            summary = (
                f"Map {state['game_no']} has {dr['legal_pool_size']} available champions. "
                f"Earlier maps removed {len(fearless_spent)} picks for both teams. Bans expire after each map."
            )
        elif withheld:
            summary = f"{notice} {available_option} {condition_or_deadline} M01 map-win remains ABSTAIN."
        elif dr["status"] == "ACTIVE_TURN" and top_cand is not None:
            summary = (
                f"Map {state['game_no']} (draft v{dr['draft_version']}) has {dr['legal_pool_size']} legal champions "
                f"({len(fearless_spent)} removed by Fearless carryover). On turn {dr['turn']} ({dr['acting_team_name']} "
                f"{dr['action_kind']}), shadow M02_L2_cond puts {top_cand['champion_name']} at "
                f"{_format_pct(float(top_cand['probability']))} with {_format_pct(dr['other_mass'])} "
                f"outside Top-{len(dr['candidates'])} (max 5! flex entropy {max_entropy:.2f} bits, "
                f"unassigned mass {_format_pct(max_unassigned)}). Pool basis is {pool_basis} "
                f"(official tournament disablements are not verified); M01 map-win remains ABSTAIN (MODEL_NOT_ADMITTED)."
            )
        else:
            summary = (
                f"Map {state['game_no']} (draft v{dr['draft_version']}) has {dr['legal_pool_size']} legal champions "
                f"({len(fearless_spent)} removed by Fearless carryover) and shadow status {dr['status']} "
                f"(max 5! flex entropy {max_entropy:.2f} bits, unassigned mass {_format_pct(max_unassigned)}). "
                f"Pool basis is {pool_basis} (official tournament disablements are not verified); "
                f"M01 map-win remains ABSTAIN (MODEL_NOT_ADMITTED)."
            )

        reserves = reserve_answer(state, request.question)
        if reserves:
            summary, sections.available_option, values = reserves
            sections.what_changed = summary[:800]
            citations.append(AgentCitation(
                citation_id="cit-next-reserves", evidence_id=state["map_id"],
                source_module="WORKSPACE", evidence_basis="PLAN_FACT", pool_basis=pool_basis,
                visibility_basis=context["visibility_scope"], as_of=dr["as_of"],
                summary="Confirmed starters and shared Fearless exclusions. Any assumed turns are conditional.",
                immutable_values=values,
            ))
        acting_team_name = dr["acting_team_name"]
        opponent_team_name = (
            enemy_name if acting_team_name == ally_name else ally_name if acting_team_name == enemy_name else None
        )
        verify_ctx = VerificationContext(
            pool_basis=pool_basis,
            pool_basis_caveats=tuple(pool_basis_caveats),
            has_spatial_proxy=False,
            has_team_vision_unknown=False,
            serving_admission=SERVING_ADMISSION,
            perspective_kind="TEAM",
            redacted_observer_fields=(),
            ally_team_name=ally_name,
            enemy_team_name=enemy_name,
            acting_team_name=acting_team_name,
            opponent_team_name=opponent_team_name,
            team_sides=team_sides,
            action_basis=action_basis,
        )
        limitations = [
            "Shadow draft range (M02_L2_cond) is an offline candidate pending G0–G8 admission (MODEL_NOT_ADMITTED).",
            "M01 map-win probability abstains (KR_GRID_03_AWAITING_SEALED_HOLDOUT).",
            f"Legal pool uses {pool_basis} ({', '.join(pool_basis_caveats) or 'none'}): tournament disablements are unverified.",
        ]
        if withheld:
            limitations.insert(0, notice)
        return self._finalize_response(
            state=state,
            context_ref=context_ref,
            request=request,
            intent="DRAFT_BRANCH",
            status="ANSWERED",
            action_basis=action_basis,
            template_summary=summary,
            sections=sections,
            citations=citations,
            pool_basis=pool_basis,
            pool_basis_caveats=pool_basis_caveats,
            abstain_reason_codes=[],
            limitations=limitations,
            invoke_rephraser=not withheld and not reserves,
            has_local_grid_archive=dr["source_mode"] == "LOCAL_GRID_ARCHIVE",
            verify_ctx=verify_ctx,
        )

    def _answer_timing_window(
        self,
        *,
        state: dict[str, Any],
        context: dict[str, Any],
        context_ref: ContextReference,
        request: AgentAskRequest,
        pool_basis: PoolBasis,
        pool_basis_caveats: list[str],
        ally_team_id: str,
        ally_name: str,
        enemy_name: str,
    ) -> dict[str, Any]:
        perspective_kind: Literal["TEAM", "OBSERVER"] = (
            request.perspective.kind if request.perspective is not None else "TEAM"
        )
        if perspective_kind == "TEAM" and ally_team_id != fixture.staff_team(state):
            raise domain.DomainError("FORBIDDEN_TEAM", "Use this workspace's team for timing decisions.", 403)
        monitor = self._plan_monitor.evaluate_workspace(
            state,
            as_of_seconds=request.as_of_seconds,
            include_correction=request.include_correction,
            perspective_kind=perspective_kind,
            perspective_team_id=ally_team_id if perspective_kind == "TEAM" else None,
        )
        win = monitor["active_window"]
        as_of_clock = _format_clock_seconds(monitor["as_of_seconds"])
        manual = win["changed_prerequisite"] == "manual_verification"
        cursor = state.get("cursor_game_ms")
        inspection = (perspective_kind != "TEAM" or request.as_of_seconds is not None
                      or state["stage"] != "REPLAY" or cursor is None or cursor // 1000 != monitor["as_of_seconds"])
        no_deadline = (manual or win["latest_feasible_start_ms"] is None
                       or (perspective_kind == "TEAM" and win["status"] != "OPEN"))
        earliest_clock = None if no_deadline else _format_clock_ms(win["earliest_game_ms"])
        latest_clock = None if no_deadline else _format_clock_ms(win["latest_feasible_start_ms"])
        ready_clock = None if no_deadline else _format_clock_ms(win["ready_deadline_ms"])
        lead_seconds = None if no_deadline else win["preparation_lead_time_ms"] // 1000
        redacted_fields = list(monitor["redacted_observer_fields"])

        citations: list[AgentCitation] = [
            AgentCitation(
                citation_id="cit-timing-window",
                evidence_id=win["window_id"],
                source_module="PLAN_MONITOR",
                evidence_basis=win["evidence_basis"],
                pool_basis=None,
                visibility_basis=win["visibility_basis"],
                as_of=as_of_clock,
                summary=(
                    f"{win['objective_name']} at {as_of_clock}: manual verification only; no automatic deadline."
                    if no_deadline else
                    f"{win['objective_name']} window at {as_of_clock} is {win['status']} "
                    f"(lifecycle {win['recommendation_lifecycle']}); latest feasible start {latest_clock}, "
                    f"ready deadline {ready_clock}, lead time {lead_seconds} s."
                ),
                immutable_values={
                    "window_status": win["status"],
                    "recommendation_lifecycle": win["recommendation_lifecycle"],
                    "as_of_clock": as_of_clock,
                    "earliest_clock": earliest_clock,
                    "latest_feasible_start_clock": latest_clock,
                    "ready_deadline_clock": ready_clock,
                    "preparation_lead_seconds": lead_seconds,
                    "changed_prerequisite": win["changed_prerequisite"],
                    "scrim_admission_status": monitor["scrim_admission_status"],
                    "m08_status": monitor["m08_dynamic_win"]["status"],
                    "perspective": perspective_kind,
                    "redacted_count": len(redacted_fields),
                },
            )
        ]

        if manual:
            # Target clocks are part of the approved plan, not telemetry or
            # evidence of an observed setup. Keep them distinct in grounding.
            citations.append(AgentCitation(
                citation_id="cit-manual-plan",
                evidence_id=f"{win['plan_id']}-v{win['plan_version']}",
                source_module="WORKSPACE", evidence_basis="PLAN_FACT",
                visibility_basis="COACH_CONFIRMED", as_of=as_of_clock,
                summary=win["status_reason"],
                immutable_values={
                    "objective": win["objective_name"], "requirement": win["status_reason"],
                    "plan_version": win["plan_version"], "automatic_window": False,
                },
            ))

        # Cite each evaluated prerequisite while strictly preserving PA37 perspective redaction.
        prereq_by_id: dict[str, dict[str, Any]] = {}
        for prereq in win["prerequisites"]:
            pid = prereq["prerequisite_id"]
            prereq_by_id[pid] = prereq
            eid = prereq["evidence_ids"][0] if prereq["evidence_ids"] else f"{win['window_id']}-{pid}"
            p_values: dict[str, Any] = {
                "prerequisite_id": pid,
                "status": prereq["status"],
                "satisfied": prereq["satisfied"],
                "required_for_window": prereq["required_for_window"],
                "evidence_basis": prereq["evidence_basis"],
                "visibility_basis": prereq["visibility_basis"],
                "reason_code": prereq["reason_code"],
            }
            if prereq["observed_at_seconds"] is not None:
                p_values["observed_at_clock"] = _format_clock_seconds(prereq["observed_at_seconds"])
            citations.append(
                AgentCitation(
                    citation_id=f"cit-prereq-{pid.replace('_', '-')}",
                    evidence_id=eid,
                    source_module="PLAN_MONITOR",
                    evidence_basis=prereq["evidence_basis"],
                    pool_basis=None,
                    visibility_basis=prereq["visibility_basis"],
                    as_of=as_of_clock,
                    summary=prereq["detail"],
                    immutable_values=p_values,
                )
            )

        # Cite latest overview bin metrics (strictly respecting TEAM perspective redaction).
        latest_bin = monitor["overview_timeline"][-1] if monitor["overview_timeline"] else None
        if latest_bin is not None:
            bin_values: dict[str, Any] = {
                "bin_clock": _format_clock_seconds(latest_bin["seconds"]),
                "drake_respawn_seconds": latest_bin["drake_respawn_seconds"],
                "allied_river_count": latest_bin["allied_river_count"],
                "allied_pit_count": latest_bin["allied_pit_count"],
                "control_wards_purchased": latest_bin["control_wards_purchased"],
                "void_grubs_allied": latest_bin["void_grubs_allied"],
                "void_grubs_enemy": latest_bin["void_grubs_enemy"],
            }
            if perspective_kind == "OBSERVER":
                bin_values["enemy_river_count"] = latest_bin["enemy_river_count"]
                bin_values["ultimate_casts_observed"] = latest_bin["ultimate_casts_observed"]
                bin_summary = (
                    f"10 s overview at {_format_clock_seconds(latest_bin['seconds'])}: allied river players "
                    f"{latest_bin['allied_river_count']}, Control Wards purchased {latest_bin['control_wards_purchased']}, "
                    f"Void Grubs {latest_bin['void_grubs_allied']}/{latest_bin['void_grubs_enemy']} "
                    f"(OBSERVER_SPATIAL_PROXY; TEAM vision unknown)."
                )
            else:
                bin_values["visibility_basis"] = "OBSERVER_ONLY_REDACTED"
                bin_summary = (
                    f"TEAM-perspective overview at {_format_clock_seconds(latest_bin['seconds'])}: "
                    f"allied river players {latest_bin['allied_river_count']}, Control Wards purchased "
                    f"{latest_bin['control_wards_purchased']}; observer-only enemy coordinates, ward purchases, "
                    f"and ultimates are redacted (OBSERVER_ONLY_REDACTED)."
                )
            citations.append(
                AgentCitation(
                    citation_id="cit-monitor-overview",
                    evidence_id=f"{monitor['map_id']}-overview-{latest_bin['seconds']}s",
                    source_module="PLAN_MONITOR",
                    evidence_basis=latest_bin["evidence_basis"],
                    pool_basis=None,
                    visibility_basis=latest_bin["visibility_basis"],
                    as_of=_format_clock_seconds(latest_bin["seconds"]),
                    summary=bin_summary,
                    immutable_values=bin_values,
                )
            )

        # Cite later correction separately from AS_KNOWN_THEN original evidence if present.
        correction_note = ""
        for mark in monitor["marks"]:
            if mark.get("later_correction"):
                corr = mark["later_correction"]
                orig = mark["original_evidence"]
                citations.append(
                    AgentCitation(
                        citation_id=f"cit-correction-{mark['mark_id']}",
                        evidence_id=corr["correction_id"],
                        source_module="PLAN_MONITOR",
                        evidence_basis=orig["evidence_basis"],
                        pool_basis=None,
                        visibility_basis=orig["visibility_basis"],
                        as_of=_format_clock_seconds(corr["arrived_at_seconds"]),
                        summary=(
                            f"Original AS_KNOWN_THEN mark at {_format_clock_seconds(orig['game_clock_seconds'])} "
                            f"preserved verbatim; separate later correction arrived at "
                            f"{_format_clock_seconds(corr['arrived_at_seconds'])} ({corr['reason_code']})."
                        ),
                        immutable_values={
                            "original_clock": _format_clock_seconds(orig["game_clock_seconds"]),
                            "correction_clock": _format_clock_seconds(corr["arrived_at_seconds"]),
                            "correction_reason_code": corr["reason_code"],
                            "corrected_status": corr["corrected_prerequisite_status"],
                        },
                    )
                )
                correction_note = (
                    f" Original AS_KNOWN_THEN evidence at {_format_clock_seconds(orig['game_clock_seconds'])} "
                    f"remains preserved alongside a separate later correction at "
                    f"{_format_clock_seconds(corr['arrived_at_seconds'])} ({corr['reason_code']})."
                )
                break

        perspective_clause = (
            f" Under TEAM perspective, {len(redacted_fields)} observer-only field families are redacted (OBSERVER_ONLY_REDACTED)."
            if perspective_kind == "TEAM"
            else ""
        )
        ward_status = prereq_by_id.get("ward_placement_vision", {}).get("status", "UNKNOWN")
        river_status = prereq_by_id.get("river_pit_proximity", {}).get("status", "UNKNOWN")
        cward_status = prereq_by_id.get("control_ward_purchase_proxy", {}).get("status", "UNKNOWN")

        what_changed = (
            f"At {as_of_clock}, {win['objective_name']} window is {win['status']} "
            f"(lifecycle {win['recommendation_lifecycle']}). {win['status_reason']}{correction_note}"
        )
        plan_impact = f"{win['consequence']}{perspective_clause}"
        if inspection:
            available_option = "Inspection only. This timestamp does not authorize a current action."
            action_basis: AgentActionBasis = "PLAN_DERIVED" if state.get("plan") else "DETERMINISTIC_RULE"
        elif win["status"] == "OPEN" and win["recommendation_lifecycle"] == "ACTIVE":
            available_option = (
                f"A plan-derived preparation option is available for {win['objective_name']}. "
                f"Start by {latest_clock} (river proximity proxy: {river_status}, Control Ward proxy: {cward_status})."
            )
            action_basis = "PLAN_DERIVED"
        else:
            available_option = f"No open execution window ({win['status']}). Hold and verify the plan's requirements."
            action_basis = "DETERMINISTIC_RULE"

        condition_or_deadline = (
            f"Preparation window opens at {earliest_clock}, latest feasible start is {latest_clock}, "
            f"ready deadline is {ready_clock} ({lead_seconds} s preparation lead time)."
        )
        if no_deadline:
            condition_or_deadline = f"Manual review, no automatic deadline. {win['status_reason']}"
        alternative = win["fallback"]
        unknowns = (
            f"Ward placement vision is {ward_status} (TEAM_VISION_UNKNOWN); river proximity and Control Ward "
            f"purchases are OBSERVER_SPATIAL_PROXY only. M08 dynamic win is ABSTAIN (M08_MODEL_NOT_ADMITTED), "
            f"and scrim telemetry is {monitor['scrim_admission_status']}."
        )
        sections = AgentAnswerSections(
            what_changed=what_changed,
            plan_impact=plan_impact,
            available_option=available_option,
            condition_or_deadline=condition_or_deadline,
            alternative=alternative,
            unknowns_and_limitations=unknowns,
        )
        summary = (
            f"At {as_of_clock}, the {win['objective_name']} timing window is {win['status']} "
            f"(lifecycle {win['recommendation_lifecycle']}, latest feasible start {latest_clock}, "
            f"ready deadline {ready_clock}). River proximity ({river_status}) and Control Ward purchases "
            f"({cward_status}) are OBSERVER_SPATIAL_PROXY only; ward placement vision remains {ward_status} "
            f"(TEAM_VISION_UNKNOWN).{perspective_clause}{correction_note} "
            f"M08 dynamic win abstains (MODEL_NOT_ADMITTED) and scrim feed is {monitor['scrim_admission_status']}."
        )

        if manual:
            summary = (
                f"At {as_of_clock}, {win['objective_name']} requires manual verification. "
                f"No automatic action or deadline. {win['status_reason']}{perspective_clause}"
            )
        if no_deadline and not manual:
            summary = (f"At {as_of_clock}, the {perspective_kind} window is {win['status']} "
                       f"({win['recommendation_lifecycle']}). {win['status_reason']}{perspective_clause}{correction_note} "
                       "Ward placement remains unknown (TEAM_VISION_UNKNOWN).")
        if inspection:
            summary = "Inspection only, not a current action. " + summary
        verify_ctx = VerificationContext(
            pool_basis=pool_basis,
            pool_basis_caveats=tuple(pool_basis_caveats),
            has_spatial_proxy=True,
            has_team_vision_unknown=True,
            serving_admission=SERVING_ADMISSION,
            perspective_kind=perspective_kind,
            redacted_observer_fields=tuple(redacted_fields),
            ally_team_name=ally_name,
            enemy_team_name=enemy_name,
            action_basis=action_basis,
        )
        limitations = [
            "River proximity and Control Ward purchases are OBSERVER_SPATIAL_PROXY, never confirmed ward placement.",
            "TEAM fog-of-war vision is unavailable (TEAM_VISION_UNKNOWN).",
            "M08 dynamic win probability is ABSTAIN (M08_MODEL_NOT_ADMITTED).",
            f"Scrim feed status: {monitor['scrim_admission_status']}.",
        ]
        if perspective_kind == "TEAM":
            limitations.append(
                f"PA37 TEAM perspective redacted {len(redacted_fields)} observer-only field families (OBSERVER_ONLY_REDACTED)."
            )
        return self._finalize_response(
            state=state,
            context_ref=context_ref,
            request=request,
            intent="TIMING_WINDOW",
            status="ANSWERED",
            action_basis=action_basis,
            template_summary=summary,
            sections=sections,
            citations=citations,
            pool_basis=pool_basis,
            pool_basis_caveats=pool_basis_caveats,
            abstain_reason_codes=[],
            limitations=limitations,
            has_local_grid_archive=monitor["source_mode"] == "LOCAL_GRID_ARCHIVE",
            verify_ctx=verify_ctx,
        )

    def _answer_scouting(
        self,
        *,
        state: dict[str, Any],
        context: dict[str, Any],
        context_ref: ContextReference,
        request: AgentAskRequest,
        pool_basis: PoolBasis,
        pool_basis_caveats: list[str],
        ally_team_id: str,
        enemy_team_id: str,
        ally_name: str,
        enemy_name: str,
    ) -> dict[str, Any]:
        attached = list(state.get("attached_scouting_findings") or [])
        assessment = state.get("assessment")
        if assessment and assessment.get("attached_scouting_findings"):
            seen_ids = {item["finding_id"] for item in attached}
            for item in assessment["attached_scouting_findings"]:
                if item["finding_id"] not in seen_ids:
                    attached.append(item)
                    seen_ids.add(item["finding_id"])

        # The requested perspective can be the reverse of the coach's.
        # Neither historical attachments nor the fixture's opening-ban study
        # may silently substitute a different opponent or a later snapshot.
        attached = [item for item in attached if item["team_id"] == enemy_team_id
                    and item["source_mode"] == self._scouting.source_mode
                    and item["finding_id"].startswith("scout:v2:")
                    and datetime.fromisoformat(item["as_of"]) <= datetime.fromisoformat(context["history_cutoff"])]
        if enemy_team_id != fixture.opponent_team(state):
            assessment = None
        citations: list[AgentCitation] = []
        has_spatial_proxy = False

        # Material plan-attached scouting findings (consequential to active/proposed plan assumptions).
        for idx, item in enumerate(attached):
            if item["evidence_basis"] == "OBSERVER_SPATIAL_PROXY":
                has_spatial_proxy = True
            citations.append(
                AgentCitation(
                    citation_id=f"cit-attached-scouting-{idx + 1}",
                    evidence_id=item["finding_id"],
                    source_module="SCOUTING",
                    evidence_basis=item["evidence_basis"],
                    pool_basis=None,
                    visibility_basis=item["visibility"],
                    as_of=item["as_of"],
                    summary=(
                        f"{item['decision_effect']} assumption '{item['target_assumption']}' "
                        f"for {item['team_name']} (n={item['denominator']}, cutoff {item['cutoff']})."
                    ),
                    immutable_values={
                        "team_name": item["team_name"],
                        "decision_effect": item["decision_effect"],
                        "denominator": item["denominator"],
                        "axis": item["axis"],
                        "cutoff": item["cutoff"],
                    },
                )
            )

        # Query ScoutingService AS_KNOWN_THEN (+24h embargo) for the opponent profile.
        as_of_ts = context["history_cutoff"]
        # A missing opponent is missing evidence, never the first available team.
        profile: dict[str, Any] | None = None
        if self._scouting.synthetic and any(
            t["team_id"] == enemy_team_id for t in self._scouting.list_teams(as_of=as_of_ts)["teams"]
        ):
            try:
                profile = self._scouting.build_profile(enemy_team_id, as_of_ts)
            except domain.DomainError:
                profile = None

        regime = profile["regime"] if profile else {}
        empty_profile = profile is not None and not profile["eligible_team_maps"]
        archival = empty_profile and regime["pre_reset_excluded_maps"] > 0
        if empty_profile:
            coverage = (
                f"{profile['team_name']} has no eligible active-era maps. "
                f"{regime['pre_reset_excluded_maps']} maps before {regime['active_reset_patch']} "
                "are excluded as PRE_RESET_ARCHIVAL."
                if archival else f"{profile['team_name']} has no eligible maps at this cutoff."
            )
            citations.append(AgentCitation(
                citation_id="cit-scouting-coverage",
                evidence_id=f"scouting-coverage-{profile['team_id']}-{profile['effective_release_cutoff']}",
                source_module="SCOUTING", evidence_basis="OBSERVED_OBJECTIVE",
                visibility_basis="OBSERVER_OBJECTIVE", as_of=profile["as_of"], summary=coverage,
                immutable_values={**regime, "team_name": profile["team_name"], "eligible_team_maps": 0},
            ))
        elif profile is not None:
            obj = profile["objectives"]
            team_fd = obj["team"]["first_dragon"]
            team_vg = obj["team"]["void_grub"]
            peer_fd = obj["matched_patch_peers"]["first_dragon"]
            citations.append(
                AgentCitation(
                    citation_id="cit-scouting-objectives",
                    evidence_id=f"scouting-obj-{profile['team_id']}-{profile['effective_release_cutoff']}",
                    source_module="SCOUTING",
                    evidence_basis="OBSERVED_OBJECTIVE",
                    pool_basis=None,
                    visibility_basis="OBSERVER_OBJECTIVE",
                    as_of=profile["as_of"],
                    summary=(
                        f"{profile['team_name']} AS_KNOWN_THEN (+{profile['embargo_hours']} h cutoff "
                        f"{profile['effective_release_cutoff']}): {profile['eligible_team_maps']} eligible maps "
                        f"({profile['eligible_series_count']} series); First Dragon {team_fd['yes']}/{team_fd['known_denominator']}, "
                        f"Void Grubs {team_vg['yes']}/{team_vg['known_denominator']} "
                        f"(matched-patch peers First Dragon {peer_fd['yes']}/{peer_fd['known_denominator']})."
                    ),
                    immutable_values={
                        **regime,
                        "team_name": profile["team_name"],
                        "eligible_team_maps": profile["eligible_team_maps"],
                        "eligible_series_count": profile["eligible_series_count"],
                        "embargo_hours": profile["embargo_hours"],
                        "first_dragon_yes": team_fd["yes"],
                        "first_dragon_known_denom": team_fd["known_denominator"],
                        "void_grub_yes": team_vg["yes"],
                        "void_grub_known_denom": team_vg["known_denominator"],
                        "peer_first_dragon_yes": peer_fd["yes"],
                        "peer_first_dragon_known_denom": peer_fd["known_denominator"],
                    },
                )
            )
            spatial = profile["spatial"]
            has_spatial_proxy = True
            citations.append(
                AgentCitation(
                    citation_id="cit-scouting-spatial",
                    evidence_id=f"scouting-spatial-{profile['team_id']}-{profile['effective_release_cutoff']}",
                    source_module="SCOUTING",
                    evidence_basis="OBSERVER_SPATIAL_PROXY",
                    pool_basis=None,
                    visibility_basis=spatial["visibility"],
                    as_of=profile["as_of"],
                    summary=(
                        f"River-entry proxy observed in {spatial['team']['observed_maps']} maps "
                        f"(bot 2+ entry observed {spatial['team']['bot_river_2p_observed']} maps, "
                        f"top 2+ entry observed {spatial['team']['top_river_2p_observed']} maps); "
                        f"TEAM vision and ward placement remain unknown."
                    ),
                    immutable_values={
                        **regime,
                        "observed_maps": spatial["team"]["observed_maps"],
                        "bot_river_2p_observed": spatial["team"]["bot_river_2p_observed"],
                        "top_river_2p_observed": spatial["team"]["top_river_2p_observed"],
                        "bot_river_2p_median_sec": spatial["team"]["bot_river_2p_median_sec"],
                        "top_river_2p_median_sec": spatial["team"]["top_river_2p_median_sec"],
                    },
                )
            )

        if assessment and assessment.get("tendency"):
            tend = assessment["tendency"]
            citations.append(
                AgentCitation(
                    citation_id="cit-assessment-tendency",
                    evidence_id=tend["source_id"],
                    source_module="ASSESSMENT",
                    evidence_basis="PLAN_FACT",
                    pool_basis=assessment.get("pool_basis", pool_basis),
                    visibility_basis=context["visibility_scope"],
                    as_of=tend["cutoff"],
                    summary=tend["finding"],
                    immutable_values={
                        "tendency_numerator": tend["numerator"],
                        "tendency_denominator": tend["denominator"],
                    },
                )
            )

        if not attached and profile is None:
            return self._build_refusal_response(
                state=state,
                context=context,
                context_ref=context_ref,
                request=request,
                intent="SCOUTING",
                status="ABSTAIN_MISSING_EVIDENCE",
                abstain_reasons=["SCOUTING_DATA_UNAVAILABLE"],
                pool_basis=pool_basis,
                pool_basis_caveats=pool_basis_caveats,
                ally_team_id=ally_team_id,
                ally_name=ally_name,
                enemy_name=enemy_name,
            )

        action_basis: AgentActionBasis = "PLAN_DERIVED" if (attached or assessment) else "DETERMINISTIC_RULE"
        if attached:
            effects = ", ".join(f"{item['decision_effect']} ({item['axis']}, n={item['denominator']})" for item in attached[:3])
            what_changed = (
                f"{len(attached)} dated scouting finding(s) are attached to the series plan: {effects}."
            )
            plan_impact = (
                f"Attached findings directly affect the linked plan assumptions; "
                f"unattached background scouting counts remain in the evidence view (AG19)."
            )
        else:
            what_changed = (
                f"No scouting findings are attached to the series plan yet. "
                f"Background AS_KNOWN_THEN profile for {profile['team_name']} covers "
                f"{profile['eligible_team_maps']} eligible maps across {profile['eligible_series_count']} series."
                if profile
                else "No scouting findings are attached to the series plan yet."
            )
            plan_impact = (
                "Background profile observations remain in the evidence view without changing the active plan "
                "until a Coach or Analyst attaches a finding to a specific plan assumption (AG19)."
            )

        abstain = empty_profile and not attached
        if empty_profile:
            summary = f"{coverage} {what_changed}" if attached else coverage
            available_option = (
                "Widen from_patch in Opponent Scouting only for archival comparison "
                "(CROSSES_REGIME_RESET_BOUNDARY)."
                if archival else "Check the scouting cutoff and wait for eligible evidence."
            )
            if attached:
                available_option = "Review dated attachments separately in Strategy Plan. " + available_option
            else:
                action_basis = "NONE"
                what_changed = coverage
                plan_impact = "No current scouting evidence supports revising the plan."
        elif profile:
            obj = profile["objectives"]
            team_fd = obj["team"]["first_dragon"]
            team_vg = obj["team"]["void_grub"]
            summary = (
                f"AS_KNOWN_THEN (+{profile['embargo_hours']} h cutoff) scouting for {profile['team_name']} covers "
                f"{profile['eligible_team_maps']} eligible maps ({profile['eligible_series_count']} series): "
                f"First Dragon {team_fd['yes']}/{team_fd['known_denominator']}, "
                f"Void Grubs {team_vg['yes']}/{team_vg['known_denominator']}. "
                f"{len(attached)} finding(s) are attached to plan assumptions; background observations stay in the evidence view. "
                f"River-entry timing is OBSERVER_SPATIAL_PROXY (TEAM_VISION_UNKNOWN); MODEL_NOT_ADMITTED."
            )
            available_option = (
                "Review attached assumptions in Strategy Plan or attach an eligible First Dragon / Void Grubs "
                "finding from Opponent Scouting." if profile["decision_findings"]
                else "Review the sample limitations in Opponent Scouting."
            )
        else:
            summary = (
                f"{len(attached)} dated scouting finding(s) are attached to workspace plan assumptions. "
                "These observations cannot predict a win."
            )
            available_option = "Inspect attached findings in Strategy Plan before activating a revision."

        sections = AgentAnswerSections(
            what_changed=what_changed,
            plan_impact=plan_impact,
            available_option=available_option,
            condition_or_deadline="Strictly bounded by the AS_KNOWN_THEN +24 h disclosure embargo.",
            alternative="Keep the current series plan unchanged if eligible denominators are sparse or ambiguous.",
            unknowns_and_limitations=(
                "Descriptive scouting only (MODEL_NOT_ADMITTED); river-entry proximity is OBSERVER_SPATIAL_PROXY "
                "with TEAM_VISION_UNKNOWN, and immaterial observations do not alter active plan intent."
            ),
        )
        scouting_perspective_kind: Literal["TEAM", "OBSERVER"] = (
            request.perspective.kind if request.perspective is not None else "TEAM"
        )
        embargo_hours = profile["embargo_hours"] if profile else 24
        verify_ctx = VerificationContext(
            pool_basis=pool_basis,
            pool_basis_caveats=tuple(pool_basis_caveats),
            has_spatial_proxy=has_spatial_proxy,
            has_team_vision_unknown=has_spatial_proxy,
            serving_admission=SERVING_ADMISSION,
            perspective_kind=scouting_perspective_kind,
            redacted_observer_fields=(
                ("enemy_player_positions", "enemy_control_ward_purchases", "enemy_ultimate_casts", "enemy_gold_economy")
                if scouting_perspective_kind == "TEAM"
                else ()
            ),
            ally_team_name=ally_name,
            enemy_team_name=enemy_name,
            action_basis=action_basis,
            allowed_extra_numbers=(str(len(attached)), str(embargo_hours), f"+{embargo_hours}"),
        )
        limitations = [
            "Scouting profiles are descriptive AS_KNOWN_THEN (+24 h embargo) summaries, not causal forecasts (MODEL_NOT_ADMITTED).",
            "River-entry timing is OBSERVER_SPATIAL_PROXY only (TEAM_VISION_UNKNOWN).",
            "Observations without material bearing on a plan assumption remain in the evidence view (AG19).",
        ]
        return self._finalize_response(
            state=state,
            context_ref=context_ref,
            request=request,
            intent="SCOUTING",
            status="ABSTAIN_MISSING_EVIDENCE" if abstain else "ANSWERED",
            action_basis=action_basis,
            template_summary=summary,
            sections=sections,
            citations=citations,
            pool_basis=pool_basis,
            pool_basis_caveats=pool_basis_caveats,
            abstain_reason_codes=["PRE_RESET_ARCHIVAL" if archival else "NO_ELIGIBLE_MAPS"] if abstain else [],
            invoke_rephraser=not empty_profile,
            has_local_grid_archive=any(
                item.get("source_mode") == "LOCAL_GRID_ARCHIVE" for item in [*attached, profile or {}]
            ),
            limitations=limitations,
            verify_ctx=verify_ctx,
        )

    def _answer_review_adaptation(
        self,
        *,
        state: dict[str, Any],
        context: dict[str, Any],
        context_ref: ContextReference,
        request: AgentAskRequest,
        pool_basis: PoolBasis,
        pool_basis_caveats: list[str],
        ally_team_id: str,
        ally_name: str,
        enemy_name: str,
    ) -> dict[str, Any]:
        perspective_kind: Literal["TEAM", "OBSERVER"] = (
            request.perspective.kind if request.perspective is not None else "TEAM"
        )
        review = state.get("review")
        review_adapt = state.get("review_adaptation")
        carried_adapt = state.get("carried_adaptation")
        revision_comp = state.get("revision_comparison")
        active_adapt = review_adapt or carried_adapt
        monitor = None

        if not review and not active_adapt and not revision_comp:
            citation = AgentCitation(
                citation_id="cit-no-review",
                evidence_id=f"workspace-{state['workspace_id']}-stage-{state['stage']}",
                source_module="WORKSPACE",
                evidence_basis="PLAN_FACT",
                pool_basis=pool_basis,
                visibility_basis=context["visibility_scope"],
                as_of=context["as_of"],
                summary=f"Workspace is in stage {state['stage']} on map {state['game_no']}; no confirmed map review or adaptation exists yet.",
                immutable_values={
                    "game_no": state["game_no"],
                    "stage": state["stage"],
                },
            )
            summary = (
                f"Abstained: map {state['game_no']} has no confirmed review or proposed next-map adaptation yet "
                f"(current stage: {state['stage']}). Complete replay and confirm the map result first."
            )
            sections = AgentAnswerSections(
                what_changed=f"No map review has been confirmed on map {state['game_no']}.",
                plan_impact="No between-map plan diff is available to evaluate.",
                available_option="Complete the active replay and confirm the disclosed map outcome to open Review.",
                condition_or_deadline="Review adaptation becomes available only after map outcome confirmation.",
                alternative="Ask about the current draft branch or replay timing window instead.",
                unknowns_and_limitations="Missing confirmed review evidence (NO_CONFIRMED_REVIEW_YET).",
            )
            verify_ctx = VerificationContext(
                pool_basis=pool_basis,
                pool_basis_caveats=tuple(pool_basis_caveats),
                has_spatial_proxy=False,
                has_team_vision_unknown=False,
                serving_admission=SERVING_ADMISSION,
                perspective_kind=perspective_kind,
                redacted_observer_fields=(),
                ally_team_name=ally_name,
                enemy_team_name=enemy_name,
                action_basis="NONE",
            )
            return self._finalize_response(
                state=state,
                context_ref=context_ref,
                request=request,
                intent="REVIEW_ADAPTATION",
                status="ABSTAIN_MISSING_EVIDENCE",
                action_basis="NONE",
                template_summary=summary,
                sections=sections,
                citations=[citation],
                pool_basis=pool_basis,
                pool_basis_caveats=pool_basis_caveats,
                abstain_reason_codes=["NO_CONFIRMED_REVIEW_YET"],
                limitations=["No confirmed map review or adaptation exists in this workspace yet."],
                verify_ctx=verify_ctx,
                invoke_rephraser=False,
            )

        citations: list[AgentCitation] = []
        has_spatial_proxy = False
        redacted_fields: list[str] = []

        if review:
            winner_name = next(
                (t["name"] for t in fixture.teams_for(state) if t["team_id"] == review["winner_team_id"]),
                review["winner_team_id"],
            )
            citations.append(
                AgentCitation(
                    citation_id="cit-map-review",
                    evidence_id=f"review-{review['map_id']}",
                    source_module="WORKSPACE",
                    evidence_basis="PLAN_FACT",
                    pool_basis=pool_basis,
                    visibility_basis=context["visibility_scope"],
                    as_of=context["as_of"],
                    summary=(
                        f"Confirmed map {review['game_no']} review: winner {winner_name}, "
                        f"{review['accepted_options']} accepted coach option(s), observed executions "
                        f"{review['observed_executions'] if review['observed_executions'] is not None else 'UNKNOWN'}."
                    ),
                    immutable_values={
                        "review_game_no": review["game_no"],
                        "winner_team_name": winner_name,
                        "accepted_options": review["accepted_options"],
                        "observed_executions": review["observed_executions"],
                    },
                )
            )

        if active_adapt:
            mark_clock = _format_clock_seconds(active_adapt["mark_game_clock_seconds"])
            diff_entries = active_adapt.get("plan_diff") or []
            diff_basis = diff_entries[0]["evidence_basis"] if diff_entries else "OBSERVER_SPATIAL_PROXY"
            if diff_basis == "OBSERVER_SPATIAL_PROXY":
                has_spatial_proxy = True
            citations.append(
                AgentCitation(
                    citation_id="cit-review-adaptation",
                    evidence_id=active_adapt["adaptation_id"],
                    source_module="PLAN_MONITOR",
                    evidence_basis=diff_basis,
                    pool_basis=None,
                    visibility_basis="TEAM_VISION_UNKNOWN" if has_spatial_proxy else context["visibility_scope"],
                    as_of=mark_clock,
                    summary=(
                        f"Adaptation '{active_adapt['alternative_label']}' from mark {active_adapt['mark_id']} "
                        f"({mark_clock}) proposes plan v{active_adapt['proposed_plan_version']} from "
                        f"v{active_adapt['prior_plan_version']} ({active_adapt['status']}, {len(diff_entries)} diff entries)."
                    ),
                    immutable_values={
                        "adaptation_id": active_adapt["adaptation_id"],
                        "mark_id": active_adapt["mark_id"],
                        "mark_clock": mark_clock,
                        "alternative_label": active_adapt["alternative_label"],
                        "prior_plan_version": active_adapt["prior_plan_version"],
                        "proposed_plan_version": active_adapt["proposed_plan_version"],
                        "adaptation_status": active_adapt["status"],
                        "diff_count": len(diff_entries),
                        "target_game_no": active_adapt["target_game_no"],
                    },
                )
            )
            for idx, entry in enumerate(diff_entries):
                if entry["evidence_basis"] == "OBSERVER_SPATIAL_PROXY":
                    has_spatial_proxy = True
                eid = entry["evidence_ids"][0] if entry["evidence_ids"] else f"{active_adapt['adaptation_id']}-diff-{idx + 1}"
                citations.append(
                    AgentCitation(
                        citation_id=f"cit-plan-diff-{idx + 1}",
                        evidence_id=eid,
                        source_module="PLAN_MONITOR",
                        evidence_basis=entry["evidence_basis"],
                        pool_basis=None,
                        visibility_basis="TEAM_VISION_UNKNOWN" if entry["evidence_basis"] == "OBSERVER_SPATIAL_PROXY" else context["visibility_scope"],
                        as_of=mark_clock,
                        summary=f"{entry['label']}: changed from '{entry['before']}' to '{entry['after']}'. {entry['reason']}",
                        immutable_values={
                            "field": entry["field"],
                            "label": entry["label"],
                            "before": entry["before"],
                            "after": entry["after"],
                        },
                    )
                )

            # Attach the linked monitor mark's original AS_KNOWN_THEN evidence and separate later correction if present.
            monitor = self._plan_monitor.evaluate_workspace(
                state,
                include_correction=True,
                perspective_kind=perspective_kind,
                perspective_team_id=ally_team_id if perspective_kind == "TEAM" else None,
            )
            redacted_fields = list(monitor["redacted_observer_fields"])
            linked_mark = next((m for m in monitor["marks"] if m["mark_id"] == active_adapt["mark_id"]), None)
            if linked_mark and linked_mark.get("later_correction"):
                corr = linked_mark["later_correction"]
                orig = linked_mark["original_evidence"]
                has_spatial_proxy = True
                citations.append(
                    AgentCitation(
                        citation_id="cit-adaptation-correction",
                        evidence_id=corr["correction_id"],
                        source_module="PLAN_MONITOR",
                        evidence_basis=orig["evidence_basis"],
                        pool_basis=None,
                        visibility_basis=orig["visibility_basis"],
                        as_of=_format_clock_seconds(corr["arrived_at_seconds"]),
                        summary=(
                            f"Preserves original AS_KNOWN_THEN mark at {_format_clock_seconds(orig['game_clock_seconds'])} "
                            f"alongside separate later correction at {_format_clock_seconds(corr['arrived_at_seconds'])} "
                            f"({corr['reason_code']})."
                        ),
                        immutable_values={
                            "original_clock": _format_clock_seconds(orig["game_clock_seconds"]),
                            "correction_clock": _format_clock_seconds(corr["arrived_at_seconds"]),
                            "correction_reason_code": corr["reason_code"],
                        },
                    )
                )

        if revision_comp:
            citations.append(
                AgentCitation(
                    citation_id="cit-revision-comparison",
                    evidence_id=f"revision-comp-{state['workspace_id']}-v{revision_comp['prior_plan_version']}",
                    source_module="ASSESSMENT",
                    evidence_basis="PLAN_FACT",
                    pool_basis=pool_basis,
                    visibility_basis=context["visibility_scope"],
                    as_of=context["as_of"],
                    summary=(
                        f"Next-map revision comparison from plan v{revision_comp['prior_plan_version']}: "
                        f"{len(revision_comp['changes'])} plan change(s), {len(revision_comp['next_pool'])} champions remaining."
                    ),
                    immutable_values={
                        "prior_plan_version": revision_comp["prior_plan_version"],
                        "change_count": len(revision_comp["changes"]),
                        "next_pool_size": len(revision_comp["next_pool"]),
                    },
                )
            )

        action_basis: AgentActionBasis = "PLAN_DERIVED" if (active_adapt or revision_comp) else "DETERMINISTIC_RULE"
        if active_adapt:
            mark_clock = _format_clock_seconds(active_adapt["mark_game_clock_seconds"])
            diff_count = len(active_adapt.get("plan_diff") or [])
            status_word = active_adapt["status"]
            what_changed = (
                f"Between-map adaptation '{active_adapt['alternative_label']}' (status {status_word}) "
                f"from mark {active_adapt['mark_id']} at {mark_clock} proposes {diff_count} structured plan diff "
                f"entry/entries from plan v{active_adapt['prior_plan_version']} to v{active_adapt['proposed_plan_version']}."
            )
            plan_impact = (
                f"Targets map {active_adapt['target_game_no']} preparation without rewriting original AS_KNOWN_THEN evidence. "
                f"{active_adapt['alternative_rationale']}"
            )
            available_option = (
                f"An authorized Coach can explicitly activate plan v{active_adapt['proposed_plan_version']} "
                f"so next-map carries it into map {active_adapt['target_game_no']} Draft."
                if status_word == "PROPOSED"
                else f"Plan v{active_adapt['proposed_plan_version']} is already activated by a Coach and carries into map {active_adapt['target_game_no']}."
            )
            condition_or_deadline = (
                "Explicit Coach activation via POST /v1/plans/{plan_id}/activate is required before next-map carry-forward."
                if status_word == "PROPOSED"
                else "Activated revision is carried forward when preparing the next map."
            )
            alternative = "Keep the prior active series plan or select a different monitor-mark adaptation before Coach activation."
            summary = (
                f"Review adaptation '{active_adapt['alternative_label']}' from mark {active_adapt['mark_id']} "
                f"({mark_clock}) updates {diff_count} plan field(s) from plan v{active_adapt['prior_plan_version']} "
                f"to v{active_adapt['proposed_plan_version']} (status {status_word}) for map {active_adapt['target_game_no']}. "
                f"Original AS_KNOWN_THEN evidence is preserved separately from any later correction; "
                f"explicit Coach activation is required and no causal victory claim is inferred (MODEL_NOT_ADMITTED)."
            )
        else:
            what_changed = (
                f"Map {review['game_no']} review is confirmed with {review['accepted_options']} accepted coach option(s) "
                f"and {review['observed_executions'] if review['observed_executions'] is not None else 'UNKNOWN'} observed executions."
                if review
                else f"Revision comparison from plan v{revision_comp['prior_plan_version']} tracks {len(revision_comp['changes'])} plan change(s)."
            )
            plan_impact = "Confirmed map picks leave both teams' Fearless pool; no next-map review adaptation has been proposed yet."
            available_option = "Select a monitor mark in Series Review to propose a structured before/after adaptation."
            condition_or_deadline = "Any proposed adaptation remains PROPOSED until explicitly activated by a Coach."
            alternative = "Proceed to the next map using the existing series intent and confirmed Fearless pool."
            summary = (
                f"Map {review['game_no']} review is confirmed ({review['accepted_options']} accepted option(s); "
                f"observed executions remain separate/unknown). Propose an adaptation from a monitor mark if you want "
                f"a structured before/after plan diff for the next map; no causal victory claim is made (MODEL_NOT_ADMITTED)."
                if review
                else f"Next-map revision comparison from plan v{revision_comp['prior_plan_version']} lists "
                f"{len(revision_comp['changes'])} change(s) and {len(revision_comp['next_pool'])} remaining champions "
                f"(MODEL_NOT_ADMITTED)."
            )

        unknowns = (
            "Map outcome does not prove a decision was bad or guarantee an alternative victory (AG12). "
            "Observed execution remains separate from coach acceptance, and MODEL_NOT_ADMITTED remains active."
        )
        sections = AgentAnswerSections(
            what_changed=what_changed,
            plan_impact=plan_impact,
            available_option=available_option,
            condition_or_deadline=condition_or_deadline,
            alternative=alternative,
            unknowns_and_limitations=unknowns,
        )
        if perspective_kind == "TEAM" and not redacted_fields:
            redacted_fields = [
                "enemy_player_positions",
                "enemy_control_ward_purchases",
                "enemy_ultimate_casts",
                "enemy_gold_economy",
            ]
        verify_ctx = VerificationContext(
            pool_basis=pool_basis,
            pool_basis_caveats=tuple(pool_basis_caveats),
            has_spatial_proxy=has_spatial_proxy,
            has_team_vision_unknown=has_spatial_proxy,
            serving_admission=SERVING_ADMISSION,
            perspective_kind=perspective_kind,
            redacted_observer_fields=tuple(redacted_fields),
            ally_team_name=ally_name,
            enemy_team_name=enemy_name,
            action_basis=action_basis,
        )
        limitations = [
            "Coach activation is required to promote any PROPOSED review adaptation to ACTIVE.",
            "Map review does not infer causal victory benefit or label a decision bad from outcome alone (AG12).",
            "MODEL_NOT_ADMITTED remains locked.",
        ]
        return self._finalize_response(
            state=state,
            context_ref=context_ref,
            request=request,
            intent="REVIEW_ADAPTATION",
            status="ANSWERED",
            action_basis=action_basis,
            template_summary=summary,
            sections=sections,
            citations=citations,
            pool_basis=pool_basis,
            pool_basis_caveats=pool_basis_caveats,
            abstain_reason_codes=[],
            limitations=limitations,
            has_local_grid_archive=monitor is not None and monitor["source_mode"] == "LOCAL_GRID_ARCHIVE",
            verify_ctx=verify_ctx,
        )
