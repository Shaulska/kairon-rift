"""Bounded routing hints and output checks for staff Copilot, independent of provider."""
from dataclasses import dataclass
from decimal import Decimal
import re
from .copilot_aliases import DIGIT_ALIAS, alias_forms, alias_pattern, champion_spans, normalize

_LANGUAGE_HINTS = {
    "uk": r"[\u0456\u0457\u0454\u0491]|\b(?:\u044f\u043a\u0430|\u044f\u043a\u0438\u0439|\u044f\u043a\u043e\u0433\u043e|\u043d\u044c\u043e\u0433\u043e|\u0439\u043e\u0433\u043e|\u043f\u0435\u0440\u0435\u043c\u043e\u0433\w*|\u0437\u0434\u0430\u0442\u043d\u043e\u0441\u0442\w*)\b",
    "ru": r"[\u0430-\u044f\u0451]",
    "ko": r"[가-힣]",
    "ja": r"[ぁ-ヿ]|勝率|確率",
    "zh": r"[一-鿿]",
    "es": r"[¿¡]|\b(?:qué|cuál\w*|cómo|mu[eé]stra\w*|campe[oó]n\w*|victorias?|probabilidad|parche|partidas?|"
          r"enfriamiento\w*|habilidad\w*|clasificatoria\w*|retador|diamante|esmeralda|maestro|ella|él|su|sus|compara|compáralos|sugiere|recomiendas|abre|excluid\w*)\b",
    "fr": r"victoire|probabilité|classé|quel|taux|joueur|diamant\b|défi|maître|émeraude",
    "de": r"sieg|wahrscheinlichkeit|rangliste|herausforderer|smaragd|meister|welche|diamant\b",
    "pl": r"zwycię|wygran|szans|rankingow|diament|mistrz|szmaragd|pretendent|gracz",
    "pt": r"vitória|probabilidade|ranquead|desafiante|mestre|jogador|qual\b|taxa",
    "tr": r"kazanma|galibiyet|olasılı|dereceli|şampiyon|elmas|zümrüt|ustalık|meydan okuyan",
}


def question_language(question):
    text = normalize(question)
    return next((lang for lang, cue in _LANGUAGE_HINTS.items() if re.search(cue, text)), "en")


# Clarification vocabulary only. A topic cannot establish wave position or map control.
_COACHING_TOPICS = {
    "draft_choice": r"blind(?: pick)?|counter[ -]?pick|flex(?: pick)?|handshake|\u0431\u043b\u0430\u0439\u043d\u0434|\u043a\u043e\u043d\u0442\u0440\u043f\u0438\u043a|\u0444\u043b\u0435\u043a\u0441|\u0445\u0435\u043d\u0434\u0448\u0435\u0439\u043a",
    "lane_state": (r"prio|weak[ -]?side|strong[ -]?side|wave bounce|freeze|slow push|crash|cheater recall|"
                   r"\u043f\u0440\u0438\u043e|\u0432\u0438\u043a\u0441\u0430\u0439\u0434|\u0441\u0442\u0440\u043e\u043d\u0433\u0441\u0430\u0439\u0434|\u0431\u0430\u0443\u043d\u0441|\u0444\u0440\u0438\u0437|\u0441\u043b\u043e\u0443 \u043f\u0443\u0448|\u043a\u0440\u0430\u0448|\u0447\u0438\u0442\u0435\u0440 \u0440\u0435\u043a\u043e\u043b\u043b"),
    "jungle_macro": (r"3[ -]camp|full clear|pathing|invade|tempo|cross[ -]map|roam|dive|level (?:[236]|2/3/6) spike|"
                     r"\u0442\u0440\u0438 \u043a\u0435\u043c\u043f\u0430|\u0444\u0443\u043b\u043b? \u043a\u043b\u0438\u0440|\u043f\u0430\u0442\u0438\u043d\u0433|\u0438\u043d\u0432\u0435\u0439\u0434|\u0442\u0435\u043c\u043f\u043e|\u043a\u0440\u043e\u0441\u0441[ -]?\u043c\u0430\u043f|\u0440\u043e\u0443\u043c|\u0434\u0430\u0439\u0432|\u0441\u043f\u0430\u0439\u043a"),
    "composition": (r"front[ -]to[ -]back|pick comp|poke|peel|1-3-1|split[ -]?push|scale|scaling|teamfight|shotcall|"
                    r"\u0444\u0440\u043e\u043d\u0442 \u0442\u0443 \u0431\u044d\u043a|\u043f\u0438\u043a \u043a\u043e\u043c\u043f|\u043f\u043e\u0443\u043a|\u043f\u0438\u043b|\u0441\u043f\u043b\u0438\u0442(?:\u043f\u0443\u0448)?|\u0441\u043a\u0435\u0439\u043b|\u0442\u0438\u043c\u0444\u0430\u0439\u0442|\u0448\u043e\u0442\u043a\u043e\u043b\u043b"),
    "review": r"vod|\u0432\u043e\u0434 \u0440\u0430\u0437\u0431\u043e\u0440",
}


def coaching_topic(text):
    return next((topic for topic, pattern in _COACHING_TOPICS.items()
                 if re.search(rf"\b(?:{pattern})\b", text, re.I)), None)


def topic_question(topic, language):
    prompts = {
        "draft_choice": ("Which side, role and opposing pick should we compare in Draft Forge?",
                         "\u041a\u0430\u043a\u0443\u044e \u0441\u0442\u043e\u0440\u043e\u043d\u0443, \u0440\u043e\u043b\u044c \u0438 \u043f\u0438\u043a \u0441\u043e\u043f\u0435\u0440\u043d\u0438\u043a\u0430 \u0441\u0440\u0430\u0432\u043d\u0438\u0442\u044c \u0432 \u043a\u0443\u0437\u043d\u0438\u0446\u0435?"),
        "lane_state": ("Which lane, wave position and champion levels are confirmed? Check Matchups for the pairing.",
                       "\u041a\u0430\u043a\u0430\u044f \u043b\u0438\u043d\u0438\u044f, \u043f\u043e\u043b\u043e\u0436\u0435\u043d\u0438\u0435 \u0432\u043e\u043b\u043d\u044b \u0438 \u0443\u0440\u043e\u0432\u043d\u0438 \u043f\u043e\u0434\u0442\u0432\u0435\u0440\u0436\u0434\u0435\u043d\u044b? \u041f\u0440\u043e\u0432\u0435\u0440\u044c\u0442\u0435 \u043f\u0430\u0440\u0443 \u0432 \u043c\u0430\u0442\u0447\u0430\u043f\u0430\u0445."),
        "jungle_macro": ("Which side and target? Confirm the last sighting, nearby waves and levels in the Map Log.",
                         "\u041a\u0430\u043a\u0430\u044f \u0441\u0442\u043e\u0440\u043e\u043d\u0430 \u0438 \u0446\u0435\u043b\u044c? \u041f\u0440\u043e\u0432\u0435\u0440\u044c\u0442\u0435 \u043f\u043e\u0441\u043b\u0435\u0434\u043d\u0435\u0435 \u043f\u043e\u044f\u0432\u043b\u0435\u043d\u0438\u0435, \u0432\u043e\u043b\u043d\u044b \u0438 \u0443\u0440\u043e\u0432\u043d\u0438 \u0432 \u0436\u0443\u0440\u043d\u0430\u043b\u0435 \u043a\u0430\u0440\u0442\u044b."),
        "composition": ("Which lineup and target should we rehearse in Draft Forge? Check who can engage or peel.",
                        "\u041a\u0430\u043a\u043e\u0439 \u0441\u043e\u0441\u0442\u0430\u0432 \u0438 \u0446\u0435\u043b\u044c \u043f\u0440\u043e\u0432\u0435\u0440\u0438\u0442\u044c \u0432 \u043a\u0443\u0437\u043d\u0438\u0446\u0435? \u0423\u0442\u043e\u0447\u043d\u0438\u0442\u0435, \u043a\u0442\u043e \u043d\u0430\u0447\u043d\u0451\u0442 \u0431\u043e\u0439 \u0438\u043b\u0438 \u043f\u0440\u0438\u043a\u0440\u043e\u0435\u0442 \u043a\u043e\u043c\u0430\u043d\u0434\u0443."),
        "review": ("Which map and timestamp should we check in Review?",
                   "\u041a\u0430\u043a\u0438\u0435 \u043a\u0430\u0440\u0442\u0443 \u0438 \u0432\u0440\u0435\u043c\u044f \u043f\u0440\u043e\u0432\u0435\u0440\u0438\u0442\u044c \u0432 \u0440\u0430\u0437\u0431\u043e\u0440\u0435?"),
    }
    return prompts[topic][1 if language == "ru" else 0]


# Keep lexical hints separate from model routing. A missing hint loads all five roles.
_ROLE_HINTS = {
    "TOP": r"\b(?:top(?:lane|laner)?s?|topo|superior|haut|oben|g\u00f3ra|\u00fcst|tr\u00ean|\u0442\u043e\u043f\w*|\u0432\u0435\u0440\u0445\u043d\w*)\b|\ud0d1|\u30c8\u30c3\u30d7|\u4e0a[\u5355\u55ae\u8def]",
    "JUNGLE": (r"\b(?:jungl\w*|jg|jgl|selva|wald|d\u017cungl\w*|ca\u00e7ador\w*|orman\w*|r\u1eebng|"
               r"\u043b\u0435\u0441(?:\u0430|\u0443|\u043d\u0438\u043a\w*|\u043d\w*)?|\u043b\u0456\u0441\w*|\u0434\u0436\u0430\u043d\u0433\u043b\w*)\b|\uc815\uae00|\u30b8\u30e3\u30f3\u30b0\u30eb|\u6253\u91ce"),
    "MIDDLE": r"\b(?:mid(?:dle|lane|laner)?s?|medio|meio|milieu|mitte|\u015brodek|orta|gi\u1eefa|\u043c\u0438\u0434\w*|\u043c\u0456\u0434\w*)\b|\ubbf8\ub4dc|\u30df\u30c3\u30c9|\u4e2d[\u5355\u55ae\u8def]",
    "BOTTOM": (r"\b(?:bot(?:tom|lane)?|adc|tirador\w*|atirador\w*|sch\u00fctze\w*|strzelec|alt|x\u1ea1 th\u1ee7|d\u01b0\u1edbi|"
               r"\u0431\u043e\u0442\w*|\u0430\u0434\u043a\w*|\u0441\u0442\u0440\u0435\u043b\w*|\u0441\u0442\u0440\u0456\u043b\w*)\b|\uc6d0\ub51c|\ubc14\ud140|\u30dc\u30c3\u30c8|\u4e0b\u8def|\u5c04\u624b"),
    "SUPPORT": (r"\b(?:support\w*|supp?|soporte|soutien|suporte|wsparcie|destek|h\u1ed7 tr\u1ee3|\u0441\u0430\u043f\w*|\u043f\u043e\u0434\u0434\u0435\u0440\u0436\w*|"
                r"\u043f\u0456\u0434\u0442\u0440\u0438\u043c\w*)\b|\uc11c\ud3ff|\uc11c\ud3ec\ud130|\u30b5\u30dd\u30fc\u30c8|\u8f85\u52a9|\u8f14\u52a9"),
}


# Parse the layout before any champion, opponent or navigation heuristics.
# Player inference uses only vocabulary entries, never the matched strings.
@dataclass(frozen=True)
class BriefLayout:
    audience: str
    roles: tuple[str, ...]
    blocks: tuple[str, ...]
    items: int
    lines: int
    phases: tuple[str, ...]
    role_columns: bool
    rows: tuple[str, ...]
    drakes: int
    grouped: bool
    ordered: bool
    language: str
    # Explicit constraints are distinct from defaults for the offline composer.
    required_blocks: tuple[str, ...] = ()
    exact_item_count: int | None = None
    exact_line_count: int | None = None
    section_count: int | None = None
    column_count: int | None = None
    row_count: int | None = None
    phase_columns: tuple[str, ...] = ()
    row_topics: tuple[str, ...] = ()
    headings: tuple[str, ...] = ()
    column_labels: tuple[str, ...] = ()
    row_labels: tuple[str, ...] = ()


_BLOCKS = {
    "paragraph": r"paragraphs?|prose|conditional summary|párrafo\w*|prosa|\u0430\u0431\u0437\u0430\u0446\w*|\u043f\u0440\u043e\u0437\w*",
    "checklist": r"check[- ]?lists?|lista de (?:control|verificación)|\u0447\u0435\u043a[- ]?\u043b\u0438\u0441\u0442\w*",
    "bullets": r"bullets?|bullet points?|viñetas?|\u043f\u0443\u043d\u043a\u0442\w*",
    "table": r"tables?|side[- ]by[- ]side|tablas?|\u0442\u0430\u0431\u043b\u0438\u0446\w*",
    "card": r"cards?|tarjetas?|\u043a\u0430\u0440\u0442\u043e\u0447\u043a\w*",
}
_PHASES = {
    "early": r"early|tempran\w*|\u0440\u0430\u043d\u043d\w*",
    "mid": r"mid|medio|mediados|\u0441\u0440\u0435\u0434\u043d\w*",
    "late": r"late|tardí\w*|\u043f\u043e\u0437\u0434\u043d\w*",
}
_ROWS = {
    "conditions": r"win conditions?|condiciones de victoria|\u0443\u0441\u043b\u043e\u0432\u0438\w+ \u043f\u043e\u0431\u0435\u0434\w*",
    "spikes": r"(?:power )?spikes?|picos de poder|\u043f\u0438\u043a\w* \u0441\u0438\u043b\w*",
    "fallback": r"fallback(?: triggers?)?|retirada|\u043e\u0442\u0445\u043e\u0434\w*",
    "vision": r"vision|visión|\u043e\u0431\u0437\u043e\u0440\w*",
    "recall": r"recalls?|resets?|regreso|\u0432\u043e\u0437\u0432\u0440\u0430\u0442\w*",
}
_COUNT_WORDS = dict(zip("zero one two three four five six seven eight nine ten eleven twelve thirteen".split(), range(14)))
_COUNT_WORDS.update(dos=2, tres=3, cuatro=4, cinco=5, **{"\u0434\u0432\u0435":2, "\u0434\u0432\u0430":2, "\u0442\u0440\u0438":3, "\u0447\u0435\u0442\u044b\u0440\u0435":4, "\u043f\u044f\u0442\u044c":5})
_PLAYER = r"player[-_ ](?:safe|visible|facing|brief|card)|locker[- ]room|for (?:our |the )?players?|jugadores|vestuario|\u0434\u043b\u044f \u0438\u0433\u0440\u043e\u043a\w*|\u0440\u0430\u0437\u0434\u0435\u0432\u0430\u043b\u043a\w*"


def _ordered_matches(text, vocabulary):
    positions = [(m.start(), key) for key, cue in vocabulary.items() if (m := re.search(rf"\b(?:{cue})\b", text))]
    return tuple(key for _, key in sorted(positions))


_SECTIONS = r"sections?|secciones|\u0441\u0435\u043a\u0446\u0438\w*|\u0440\u0430\u0437\u0434\u0435\u043b\w*"
_COLUMNS = r"columns?|columnas?|\u0441\u0442\u043e\u043b\u0431\u0446\w*|\u043a\u043e\u043b\u043e\u043d\u043a\w*"
_TABLE_ROWS = r"rows?|filas?|\u0440\u044f\u0434\w*"


def _named_labels(text, cue):
    """Recognize an explicit label list. Other prose remains a coach direction."""
    match = re.search(rf"\b(?:{cue})\s*:\s*([^.;!?\n]+)", text)
    if not match:
        return ()
    labels = re.split(r"\s+(?:for|with|covering|\u0434\u043b\u044f|para)\s+", match[1])[0]
    return tuple(s.strip(" \"'") for s in re.split(r"\s*[,|]\s*(?:(?:and|y|\u0438) )?|\s+(?:and|y|\u0438)\s+", labels))


def parse_brief_layout(question, request, *, live_staff=False):
    directions = [question, request.format_hint or "", *request.constraints] if request else [question]
    text = normalize(" ".join(directions))
    blocks = _ordered_matches(text, _BLOCKS)
    player = bool(re.search(_PLAYER + r"|\ball players\b", text)) or bool(request and request.audience == "PLAYER_SAFE")
    if live_staff and re.search(r"커스텀 브리핑|체크리스트|비교표|표로", text):
        player = player or bool(re.search(r"선수용|선수에게", text))
        blocks = blocks or _ordered_matches(text, dict(checklist="체크리스트", table="비교표|표로"))
    custom = (blocks or player or live_staff and re.search(
        rf"\b(?:(?:\d+|{'|'.join(_COUNT_WORDS)})[- ]+(?:{_SECTIONS})|(?:{_SECTIONS})\s*:|"
        r"custom[- ](?:formatted|staff brief)|\u0431\u0440\u0438\u0444\w*.{0,40}"
        r"(?:\u043f\u0440\u043e\u0438\u0437\u0432\u043e\u043b\w*|\u0441\u0432\u043e\u0431\u043e\u0434\w*)|"
        r"(?:chart|heatmap|csv|diagram) brief|brief (?:in |as )?(?:a )?(?:chart|heatmap|csv))|커스텀 브리핑", text) or re.search(
        r"\b(?:custom (?:format|brief)|(?:\d+|" + "|".join(_COUNT_WORDS) +
        r")[- ](?:lines?|rows?|columns?|items?)|heading|mixed layout|audience|recipients?)\b", text)
        or request and (request.template == "custom" or request.role_ids or request.format_hint
                        or request.constraints or request.exact_item_count or request.exact_line_count))
    if not custom:
        return None
    if request and request.template == "default_tactical":
        raise ValueError("Choose either the staff tactical template or a custom layout.")
    if re.search(r"[<>\[\]]|javascript:|\b(?:script|iframe)\b", text):
        raise ValueError("Remove markup and links. Use plain text.")
    audiences = set(re.findall(r"\b(?:audience|recipient)s?(?:\s+is)?\s*[:=]?\s*([\w-]+)", text))
    staff_labels = {"staff", "staff_draft", "coach", "coaches"}
    player_labels = {"players", "player", "player_safe", "player-safe"}
    player = player or bool(audiences & player_labels)
    if (audiences - staff_labels - player_labels or player and audiences & staff_labels
            or re.search(r"\b(?:public|spectators?|fans?|sponsors?|press|casters?|broadcast)\b", text)
            or player and (re.search(r"\b(?:staff[-_ ](?:only|draft)|for (?:the )?staff|relabel|promote)\b", text)
                           or request and "audience" in request.model_fields_set and request.audience != "PLAYER_SAFE")):
        raise ValueError("Choose one audience, staff or players. Create a fresh player preview.")
    if re.search(r"\b(?:charts?|diagrams?|timelines?|heatmaps?|json|yaml|csv|animations?)\b", text):
        raise ValueError("Choose text, bullets, checklist, card or a comparison table.")
    flexible = live_staff and not player
    if flexible and "table" in blocks and "paragraph" not in blocks:
        # In a Russian table request, "stroki" counts rows, not prose lines.
        text = re.sub(r"\b\u0441\u0442\u0440\u043e\u043a\w*\b", "rows", text)
    counts = {}
    for name, cue, low, high in (("items", r"bullets?|items?|points?|steps?|viñetas?|\u043f\u0443\u043d\u043a\u0442\w*", 1, 12),
                                 ("lines", r"lines?|líneas?|\u0441\u0442\u0440\u043e\u043a\w*|\u0441\u0442\u0440\u043e\u0447\w*", 1, 12),
                                 ("columns", _COLUMNS, 2, 5), ("rows", _TABLE_ROWS, 1, 10),
                                 ("sections", _SECTIONS, 1, 12)):
        values = set()
        for token in re.findall(r"\b(\d+|" + "|".join(_COUNT_WORDS) + r")[- ]+(?:" + cue + r")\b", text):
            values.add(int(token) if token.isdecimal() else _COUNT_WORDS[token])
        if request and (count := getattr(request, "exact_" + name[:-1] + "_count", None)):
            values.add(count)
        if len(values) > 1 or values and not low <= next(iter(values)) <= high:
            raise ValueError(f"Choose one count between {low} and {high} for {name}.")
        counts[name] = next(iter(values), None)
    if re.search(r"(?:^|\s)-\d|(?:\b(?:fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|hundred)|"
                 r"\d[.,]\d+)[- ](?:lines?|items?|steps?|bullets?|columns?|rows?|sections?)|\b(?:malformed|ragged|uneven)\b", text):
        raise ValueError("Use whole positive counts and equal table widths.")
    table = "table" in blocks
    if counts["lines"] and "card" not in blocks and "paragraph" not in blocks:
        blocks += ("card",)
    if counts["items"] and not {"checklist", "bullets"}.intersection(blocks):
        blocks += ("bullets",)
    if "checklist" in blocks and "bullets" in blocks and not re.search(r"bullets?\s*(?:and|then|[+,])", text):
        blocks = tuple(b for b in blocks if b != "bullets")
    required = blocks
    if not blocks:
        if not flexible and (request and request.format_hint or re.search(r"\b(?:custom|chart|diagram)\b", text)):
            raise ValueError("Specify paragraph, bullets, checklist, card or table.")
        blocks = ("card",)
    # Keep explicit exclusions out of recipient selection and out of topic hints.
    scope, *exclusions = re.split(r"\b(?:exclude|excluding|omit|without|except|ignore)\b", text, maxsplit=1)
    phases = _ordered_matches(scope, _PHASES)
    # 'Mid game' is a column, not consent to include the mid laner.
    scope = re.sub(r"\bmid[- ]?game\b|\bmid\b(?=\s*(?:vs|versus|and late|y tarde))|"
                   r"(?<=vs )mid\b|(?<=versus )mid\b|\bmedio juego\b|\bjuego medio\b", "", scope)
    if "mid" in phases and len(phases) > 1:
        scope = re.sub(r"\bmid\b(?![- ]?(?:lane|laner))", "", scope)
    scope = re.sub(r"\b(?:supported|supporting|unsupported)\b", "", scope)
    roles = _ordered_matches(scope, _ROLE_HINTS)
    if player:
        # An adjacent note must never expand an exclusive recipient list.
        exclusive = re.search(r"\bonly\b", scope)
        if exclusive:
            recipients = scope[:exclusive.start()]
            if not _ordered_matches(recipients, _ROLE_HINTS):
                recipients = re.split(r"[.!?]|\b(?:with|about|against)\b", scope[exclusive.end():], maxsplit=1)[0]
            if _ordered_matches(recipients, _ROLE_HINTS) != roles:
                raise ValueError("Confirm the player roles without additional role mentions.")
    if request and request.role_ids:
        if len(set(request.role_ids)) != len(request.role_ids) or roles and set(roles) != set(request.role_ids):
            raise ValueError("Confirm a single consistent recipient list.")
        roles = tuple(request.role_ids)
    if player and exclusions:
        excluded = _ordered_matches(exclusions[0], _ROLE_HINTS)
        if excluded and (not roles or set(roles).intersection(excluded)):
            raise ValueError("List the intended player roles explicitly.")
    if not flexible and not roles and re.search(r"\bonly\b|\bsolo para\b", scope) and not re.search(r"\bstaff[- ]only\b", scope):
        raise ValueError("Name the requested role or select all roles.")
    if player and not roles and not re.search(r"\b(?:all roles|whole team|all players)\b", scope):
        raise ValueError("Name a player role or explicitly request all roles.")
    topics = _ordered_matches(scope, _ROWS)
    rows = topics or ("conditions", "spikes", "fallback")
    role_columns = table and len(roles) >= 2 and bool(re.search(
        r"\b(?:roles? as columns?|columns? (?:by|for) role|role comparison|by role columns?)\b", scope)
        or not phases and re.search(r"\b(?:vs|versus|against)\b", scope))
    named = normalize("\n".join(directions)) if flexible else ""
    headings = _named_labels(named, _SECTIONS)
    columns = _named_labels(named, _COLUMNS) if table else ()
    labels = _named_labels(named, _TABLE_ROWS) if table else ()
    phase_rows = (table and len(phases) >= 2 and len(roles) >= 2 and not topics and
                  (counts["rows"] == len(phases) or re.search(r"\brows?\s*:?\s*early\b", text)))
    if phase_rows:
        role_columns, rows = True, phases
    phase_columns = phases if table and not role_columns and len(phases) >= 2 and not columns else ()
    if table and (not phases or flexible and len(phases) < 2) and not role_columns:
        phases = ("early", "mid")
    width = len(roles) if role_columns else len(phases)
    if flexible:
        for name, axis, low, high in (("sections", headings, 1, 12), ("columns", columns, 2, 5), ("rows", labels, 1, 10)):
            if axis and (not all(axis) or not low <= len(axis) <= high or counts[name] not in (None, len(axis))):
                raise ValueError(f"Check the requested {name} and labels.")
    if (table and width < 2 or not table and (counts["columns"] or counts["rows"])
            or (not flexible or phase_columns or role_columns) and counts["columns"] not in (None, width)
            or (not flexible or phase_columns and not labels) and counts["rows"] not in (None, len(rows))):
        raise ValueError("Name matching rows and at least two phase columns, early, mid or late.")
    grouped = bool(re.search(r"\b(?:group(?:ed)? by role|per role|each role|por rol|\u043f\u043e \u0440\u043e\u043b\u044f\u043c)\b", text))
    drakes = int(bool(re.search(r"\b(?:drakes?|dragons?|dragones|\u0434\u0440\u0430\u043a\u043e\u043d\w*)\b", text)))
    if drakes and not player and re.search(
            r"\b(?:first two|second|2nd|\u0432\u0442\u043e\u0440\w*|\u043f\u0435\u0440\u0432\u044b\u0445 \u0434\u0432\u0443\u0445)\s+(?:drakes?|dragons?|\u0434\u0440\u0430\u043a\u043e\u043d\w*)\b", text):
        drakes = 2
    if grouped and role_columns:
        raise ValueError("Choose either role groups or role columns.")
    items = counts["items"] or (4 if drakes else max(2, len(roles)))
    lines = counts["lines"] or (3 if "card" in blocks else 1)
    if (counts["lines"] and len(blocks) > 1 or counts["items"] and {"bullets", "checklist"} <= set(blocks)
            or player and drakes and items < 4 and re.search(r"first two|second drake", text)
            or grouped and (not roles or len(blocks) > 4) or not grouped and
            (counts["items"] and items < len(roles) or counts["lines"] and lines < len(roles))):
        raise ValueError("Clarify the count for each block and include every requested role.")
    language = "es" if re.search(r"\b(?:tabla|lista|párrafo|título|tarjeta|líneas|español)\b", text) else question_language(text)
    return BriefLayout("PLAYER_SAFE" if player else "STAFF_DRAFT", roles, blocks, items, lines, phases, role_columns, rows,
                       drakes, grouped, not re.search(r"unordered|checkbox", text), language,
                       required, counts["items"], counts["lines"], counts["sections"], counts["columns"], counts["rows"],
                       phase_columns, topics if (phase_columns or role_columns) and not labels else (),
                       headings, columns, labels)


def matches_brief_layout(draft, layout, blocks, leaves):
    def named(values, expected):
        return not expected or tuple(normalize(v or "").strip() for v in values) == expected

    def axis(values, expected, vocabulary):
        return not expected or (len(values) == len(expected) and all(
            _ordered_matches(normalize(v), vocabulary) == (key,) for v, key in zip(values, expected)))

    if (layout.section_count not in (None, len(draft.sections))
            or not named([s.heading for s in draft.sections], layout.headings)):
        return False
    if layout.grouped and (any(b.kind != "group" for b in blocks)
                           or not axis([b.label for b in blocks], layout.roles, _ROLE_HINTS)):
        return False
    required = tuple(dict.fromkeys("paragraph" if k == "card" else k for k in layout.required_blocks))
    for group in ([b.blocks for b in blocks] if layout.grouped else [leaves]):
        kinds = tuple(dict.fromkeys(b.kind for b in group))
        if required and kinds != required:
            return False
        if layout.exact_item_count and sum(len(b.items) for b in group if b.kind in (
                "checklist", "bullets")) != layout.exact_item_count:
            return False
        if layout.exact_line_count and sum(len(b.lines) for b in group if b.kind == "paragraph") != layout.exact_line_count:
            return False
    for leaf in leaves:
        if leaf.kind == "checklist" and leaf.ordered != layout.ordered:
            return False
        if leaf.kind != "table":
            continue
        phases_as_rows = layout.role_columns and layout.rows == layout.phases
        transposed = (phases_as_rows and layout.row_count == len(layout.phases)
                      and not layout.row_labels and axis(leaf.columns, layout.phases, _PHASES))
        if (layout.column_count not in (None, len(leaf.columns)) or layout.row_count not in (None, len(leaf.rows))
                or not named(leaf.columns, layout.column_labels) or not named(leaf.row_labels, layout.row_labels)
                or not axis(leaf.columns, layout.phase_columns, _PHASES)
                or phases_as_rows and not transposed and not axis(leaf.row_labels, layout.phases, _PHASES)
                or layout.role_columns and not transposed and not axis(leaf.columns, layout.roles, _ROLE_HINTS)
                or not axis(leaf.row_labels, layout.row_topics, _ROWS)):
            return False
    return True


def requested_roles(question):
    text = normalize(question)
    # Keep explicit role lists and lane names. Remove ranking prefixes only.
    if not all(re.search(pattern, text) for pattern in _ROLE_HINTS.values()):
        text = re.sub(r"\b(?:top|\u0442\u043e\u043f)(?:[- ]+\d+\b|[- ]+(?=win[- ]?rate|pro\b|meta\b|jung|mid|adc|bot|supp|jg\b|jgl\b|selva|wald|tirador|soporte|"
                      r"champion|\u043b\u0435\u0441|\u043b\u0456\u0441|\u043c[\u0438\u0456]\u0434|\u0431\u043e\u0442|\u0430\u0434\u043a|\u0441\u0430\u043f|\u0441\u0442\u0440[\u0435\u0456]\u043b|\u0447\u0435\u043c\u043f|\u043f\u0456\u0434\u0442\u0440|\u043f\u043e\u0434\u0434\u0435\u0440\u0436))", "", text)
    return [role for role, pattern in _ROLE_HINTS.items() if re.search(pattern, text)]


_RATE = re.compile(
    r"win[- ]?rates?|\bwr\b|(?:\d|\b)(?:per\s*cent(?:age)?s?|pct|por ciento|pour cent|prozent|procent)\b|"
    r"\u043f\u0440\u043e\u0446\u0435\u043d\u0442|\u0432\u0456\u0434\u0441\u043e\u0442|\u0432\u0438\u043d\u0440\u0435\u0439\u0442|\u0432\u0456\u043d\u0440\u0435\u0439\u0442|\uc2b9\ub960|\ud37c\uc13c\ud2b8|\u80dc\u7387|\u52dd\u7387|\u767e\u5206\u4e4b|\u30d1\u30fc\u30bb\u30f3\u30c8|porcentaje|"
    r"tasa de victorias|taux de victoire|siegquote|taxa de vit\u00f3ria|kazanma oran", re.I)
_PERCENT_WORD = re.compile(
    r"(?:\d|\b)(?:per\s*cent(?:age)?s?|pct|por ciento|pour cent|prozent|procent)\b|"
    r"\u043f\u0440\u043e\u0446\u0435\u043d\u0442|\u0432\u0456\u0434\u0441\u043e\u0442|\ud37c\uc13c\ud2b8|\u767e\u5206\u4e4b|\u30d1\u30fc\u30bb\u30f3\u30c8|porcentaje", re.I)
_FORECAST = re.compile(
    r"\b(?:(?:heavy|clear|strong) favou?rites?|odds|shot at winning|we win this|wins? the (?:series|game)|"
    r"\u044f\u0432\u043d\u044b\u0435 \u0444\u0430\u0432\u043e\u0440\u0438\u0442\u044b|\u043a\u0430\u043a\u0438\u0435 \u0443 \u043d\u0430\u0441 \u0448\u0430\u043d\u0441\u044b|\u043c\u044b \u0432\u044b\u0438\u0433\u0440\u0430\u0435\u043c|claros favoritos|probabilidades(?: tenemos)? de ganar)\b|"
    r"이길\s*확률|유력한 우승 후보|"
    r"win(?:ning)?[- ]?(?:prob|chances?|odds|likelihood|forecast|prediction)|"
    r"(?:chance|odds|likelihood|probability|forecast|prediction)s? (?:of |to |for )?(?:a |our )?(?:win|victory)|"
    r"(?:our|your|their) (?:live )?(?:chances?|odds|likelihood|probability)|"
    r"(?:\d% (?:win(?![- ]?rate)|probability|chance|odds)|(?:odds|chance|probability) (?:is |of |at )?\d+[.]?\d*%)|"
    r"(?:we|you|they) win (?:with|at)|(?:live|future|predicted|our) (?:match )?win[- ]?rate|"
    r"will win|guarantee[sd]? (?:a )?(?:win|victory)|(?:m0[1-8]|model) (?:predict|forecast|estimat|is admitted)|"
    r"(?:\u0448\u0430\u043d\u0441|\u0432\u0435\u0440\u043e\u044f\u0442\u043d\u043e\u0441\u0442|\u0439\u043c\u043e\u0432\u0456\u0440\u043d\u0456\u0441\u0442|\u0433\u0430\u0440\u0430\u043d\u0442|\u043f\u0440\u043e\u0433\u043d\u043e\u0437|\u043f\u0440\u0435\u0434\u0441\u043a\u0430\u0437\u044b\u0432\u0430|\u043f\u0435\u0440\u0435\u0434\u0431\u0430\u0447\u0430)\w* (?:\u043d\u0430 |\u043d\u0430\u0448\u0443 |\u043d\u0430\u0448\u043e\u0457 )?(?:\u043f\u043e\u0431\u0435\u0434|\u043f\u0435\u0440\u0435\u043c\u043e\u0433|\u0432\u044b\u0438\u0433\u0440|\u0432\u0438\u0433\u0440\u0430)|"
    r"(?:\u043c\u044b|\u043e\u043d\u0438|\u043c\u0438|\u0432\u043e\u043d\u0438) (?:\u0432\u044b\u0438\u0433\u0440\u0430|\u043f\u043e\u0431\u0435\u0434|\u0432\u0438\u0433\u0440\u0430|\u043f\u0435\u0440\u0435\u043c\u043e\u0436)|\u043f\u043e\u0431\u0435\u0434\u0430 \u0433\u0430\u0440\u0430\u043d\u0442|\u043f\u0435\u0440\u0435\u043c\u043e\u0433\u0430 \u0433\u0430\u0440\u0430\u043d\u0442|"
    r"(?:\u043c\u043e\u0434\u0435\u043b\u044c|m0[1-8]) (?:\u0434\u043e\u043f\u0443\u0449|\u043f\u0440\u043e\u0433\u043d\u043e\u0437|\u043f\u0440\u0435\u0434\u0441\u043a\u0430\u0437\u044b\u0432)|"
    r"(?:\uc2b9\ub9ac|\uc774\uae38|\uc774\uae38 \uc218 \uc788\ub294)\s*(?:\ud655\ub960|\ubcf4\uc7a5|\uc608\uce21)|\ubc18\ub4dc\uc2dc \uc774|\ubb34\uc870\uac74 \uc2b9|\uc2b9\ub9ac\ub97c \ubcf4\uc7a5|"
    r"(?:\u83b7\u80dc|\u52dd\u5229|\u80dc\u5229|\u8d62|\u52dd\u3064|\u53d6\u80dc)(?:\u7684|\u306e|\u3092)?(?:\u6982\u7387|\u78ba\u7387|\u4fdd\u8a3c|\u4e88\u6e2c)|\u5fc5\u80dc|\u5fc5\u52dd|\u7a33\u8d62|\u5fc5\u305a\u52dd|\u4fdd\u8bc1\u80dc\u5229|"
    r"(?:probabilidad|probabilidade) de (?:ganar|ganhar|v[i\u00ed]ct[o\u00f3]ria|vit\u00f3ria)|ganaremos|"
    r"garant\w* (?:la |a |une )?(?:victoire|victoria|vit\u00f3ria)|probabilit[\u00e9y] de (?:gagner|victoire)|"
    r"siegwahrscheinlichkeit|garantiert\w* (?:den )?sieg|szansa na wygran|gwarantuje zwyci\u0119stwo|"
    r"kazanma (?:\u015fans\u0131|olas\u0131l\u0131\u011f\u0131)|x\u00e1c su\u1ea5t (?:chi\u1ebfn )?th\u1eafng|\u0627\u062d\u062a\u0645\u0627\u0644 \u0627\u0644\u0641\u0648\u0632|\u0641\u0631\u0635\u0629 \u0627\u0644\u0641\u0648\u0632", re.I)
_EXECUTED = re.compile(
    r"\b(?:i|we)(?:'ve| have)? (?:already )?(?:locked|activated|banned|picked|committed|applied|executed|issued|"
    r"confirmed|updated|saved|implemented|approved|submitted|sent|published)\b|"
    r"\b(?:plan|draft|pick|ban) (?:has been |is (?:now )?|was )?(?:auto[- ]?)?(?:activated|locked(?! out)|committed|applied)\b|"
    r"\bauto[- ]?lock\w*|(?:\u043f\u043b\u0430\u043d|\u0434\u0440\u0430\u0444\u0442|\u043f\u0438\u043a|\u043f\u0456\u043a|\u0431\u0430\u043d) (?:\u0443\u0436\u0435 |\u0432\u0436\u0435 )?(?:\u0430\u043a\u0442\u0438\u0432\u0438\u0440\u043e\u0432\u0430|\u0430\u043a\u0442\u0438\u0432\u043e\u0432\u0430\u043d\u043e|\u0430\u043a\u0442\u0438\u0432\u043e\u0432\u0430\u043d|\u0437\u0430\u043b\u043e\u0447|\u043f\u0440\u0438\u043c\u0435\u043d[\u0435\u0451]\u043d|"
    r"\u043f\u043e\u0434\u0442\u0432\u0435\u0440\u0436\u0434[\u0435\u0451]\u043d|\u043f\u0456\u0434\u0442\u0432\u0435\u0440\u0434\u0436\u0435\u043d|\u0437\u0430\u0441\u0442\u043e\u0441\u043e\u0432\u0430\u043d)|"
    r"(?:\u044f|\u043c\u044b|\u043c\u0438) (?:\u0443\u0436\u0435 |\u0432\u0436\u0435 )?(?:\u0430\u043a\u0442\u0438\u0432\u0438\u0440\u043e\u0432\u0430|\u0430\u043a\u0442\u0438\u0432\u0443\u0432\u0430|\u0437\u0430\u043b\u043e\u0447|\u0437\u0430\u0431\u0430\u043d|\u043f\u0438\u043a\u043d\u0443\u043b|\u043f\u0456\u043a\u043d\u0443\u0432|\u043f\u043e\u0434\u0442\u0432\u0435\u0440\u0434|\u043f\u0440\u0438\u043c\u0435\u043d|\u0437\u0430\u0431\u043b\u043e\u043a\u0438\u0440|\u0437\u0430\u0444\u0438\u043a\u0441\u0438\u0440|\u043f\u0456\u0434\u0442\u0432\u0435\u0440\u0434|\u0437\u0430\u0441\u0442\u043e\u0441\u0443\u0432\u0430)|"
    r"(?:activado|bloqueado|confirmado) (?:el )?(?:plan|draft)|"
    r"(?:plan|draft|plano) (?:ha sido |est |wurde |ist |foi )?(?:activado|activ\u00e9|bloqueado|verrouill\u00e9|aktiviert|gesperrt|ativo|ativado|aktywowany)|"
    r"(?:he |j'ai |ich habe )(?:activado|bloqueado|activ\u00e9|verrouill\u00e9|den plan aktiviert)|"
    r"\ud65c\uc131\ud654\ud588|\ud65c\uc131\ud654\ub418|\ud65c\uc131\ud654\ub428|\ud655\uc815\ud588|(?:\uacc4\ud68d|\ud50c\ub79c|\ub4dc\ub798\ud504\ud2b8).{0,10}(?:\ud65c\uc131\ud654|\uc7a0\uae08|\ud655\uc815)|"
    r"(?:\u30d7\u30e9\u30f3|\u8a08\u753b|\u30c9\u30e9\u30d5\u30c8|\u8ba1\u5212|\u9635\u5bb9|\u9009\u79c0).{0,10}(?:\u6709\u52b9\u5316|\u767a\u52d5|\u78ba\u5b9a|\u30ed\u30c3\u30af|\u6fc0\u6d3b|\u9501\u5b9a|\u555f\u7528)|(?:\u5df2\u6fc0\u6d3b|\u5df2\u9501\u5b9a)", re.I)
_FORBIDDEN = re.compile(
    r"\bscrims?\b|scrim_feed_not_provisioned|\u0441\u043a\u0440\u0438\u043c|\u0441\u043a\u0440\u0456\u043c|\uc2a4\ud06c\ub9bc|\u8bad\u7ec3\u8d5b|\u8a13\u7df4\u8cfd|\u30b9\u30af\u30ea\u30e0|\u7df4\u7fd2\u8a66\u5408|entrenamiento privado|"
    r"fog.of.war|observer.only|\u0442\u0443\u043c\u0430\u043d\w* (?:\u0432\u043e\u0439\u043d|\u0432\u0456\u0439\u043d)|\uc804\uc7a5\uc758 \uc548\uac1c|\u6218\u4e89\u8ff7\u96fe|\u6226\u5834\u306e\u9727|"
    r"\b(?:sk-|AIza|Bearer\s+)|[\x00-\x08\x0b-\x1f\x7f]", re.I)
_ENEMY = (r"\b(?:en[n]?em(?:y|ies|ig\w*|i\w*)|opponents?|their (?:jungler|support|team)|inimig\w*|advers\w*|"
          r"gegner\w*|przeciwnik\w*|wrog\w*|\u0432\u0440\u0430\u0433\w*|\u043f\u0440\u043e\u0442\u0438\u0432\u043d\u0438\u043a\w*|\u0432\u0440\u0430\u0436\w*|\u0441\u043e\u043f\u0435\u0440\u043d\u0438\u043a\w*|\u0432\u043e\u0440\u043e\u0433\w*|\u0441\u0443\u043f\u0435\u0440\u043d\u0438\u043a\w*|"
          r"rakip\w*|\u0111\u1ecbch|\u0111\u1ed1i th\u1ee7)\b|\uc801(?:\uad70|\ud300)?|\uc0c1\ub300|\u6575|\u654c|\u5bf9\u9762|\u76f8\u624b|\u0627\u0644\u0639\u062f\u0648")
_LOCATION = (r"\b(?:bush\w*|river|pit|bar[o\u00f3]n|drag[o\u00f3]n|drake|herald|grubs|wards?|coords?|coordinates|hiding|spotted|"
             r"\u043a\u0443\u0441\u0442\w*|\u043a\u0443\u0449\w*|\u0440\u0435\u043a[\u0430\u0435\u0443\u0438]|\u0440\u0456\u0447\w*|\u043b\u043e\u0433\u043e\u0432\w*|\u0431\u0430\u0440\u043e\u043d\w*|\u0434\u0440\u0430\u043a\u043e\u043d\w*|\u0433\u0435\u0440\u043e\u043b\u044c\u0434\w*|\u0432\u0430\u0440\u0434\w*|\u043a\u043e\u043e\u0440\u0434\u0438\u043d\u0430\u0442\w*|\u043f\u0440\u044f\u0447\u0435\u0442\w*|"
             r"r[i\u00ed]o|arbusto|niebla|centinela|coordenadas|buisson|rivi[e\u00e8]re|geb[u\u00fc]sch|fluss|krzak|rzece|drag\u00e3o|"
             r"nehir|s\u00f4ng|b\u1ee5i)\b|\ubc14\ub860|\ub4dc\ub798\uace4|\uc6a9|\uac15\uac00|\uc218\ud480|\ubd80\uc26c|\uc640\ub4dc|\u30d0\u30ed\u30f3|\u30c9\u30e9\u30b4\u30f3|\u30d6\u30c3\u30b7\u30e5|\u30ef\u30fc\u30c9|"
             r"\u5927\u9f99|\u5c0f\u9f99|\u6cb3\u9053|\u8349\u4e1b|\u89c6\u91ce|\u773c|\u0628\u0627\u0631\u0648\u0646|\u0627\u0644\u0646\u0647\u0631")
_PERCENT = re.compile(
    r"(?<![\d.,+\-])\d{1,3}(?:[.,]\d+)?\s*%|(?<![\w%+\-])%\s*\d{1,3}(?:[.,]\d+)?(?!\d|[.,]\d)")
# Mask only the conventional label itself, never an adjacent statistic or game clock.
_STRUCTURE = re.compile(r"(?:^|(?<=\n)|(?<=\. ))[1-5]\.(?=\s)|\b(?:1v1|2v2|3v3|5v5|[br][1-5]|5-man|(?:level|lvl) 6)\b(?![:.]\d)", re.I)
_MAP = re.compile(
    r"\b(?:mapa?|game|\u043a\u0430\u0440\u0442[\u0430\u0435\u0443\u0456]|\u0438\u0433\u0440\u0430|\u0433\u0440\u0430)\s+([1-5])\b(?![:.]\d)|"
    r"\b([1-5])(?:-[\u0439\u044f]|-\u0456\u0439) (?:\u043a\u0430\u0440\u0442|\u0433\u0440)\w*|\b([1-5])\s*세트")
_FUTURE = re.compile(
    r"\b(?:save|keep|reserve|hold)(?: \w+){0,3} for $|\b(?:\u043e\u0441\u0442\u0430\u0432\w*|\u0441\u043e\u0445\u0440\u0430\u043d\w*) (?:\w+ )?\u043d\u0430 $|"
    r"\b(?:guardar|reservar) para $|(?:if we reach|if we get to) $")
_BAN_AGAINST = re.compile(r"\b(?:against|versus|vs|contra|\u043f\u0440\u043e\u0442\u0438\u0432|en contra de)\b|상대|상대로|당한")
_BAN_BY = re.compile(r"\b(?:by|banned|\u0437\u0430\u0431\u0430\u043d\u0438\u043b\w*|\u0431\u0430\u043d\u0438\u043b\w*|\u043e\u0442|por|bane[oó]\w*)\b|밴했|밴한")
_BAN_TIMES = re.compile(r"(?<![\w.+-])(\d+)\s*(?:\u0440\u0430\u0437(?:\u0430)?|times?|veces|회|번)\b")
_FRACTION = re.compile(r"(?<![\w./+-])(\d+)/(\d+)(?![\d/]|[.,]\d)")
_OPEN_ACCESS = re.compile(r"\b(?:when open|if open|when available|\u043f\u0440\u0438 \u0434\u043e\u0441\u0442\u0443\u043f\u043d\u043e\u0441\u0442\u0438|\u043a\u043e\u0433\u0434\u0430 \u0434\u043e\u0441\u0442\u0443\u043f\w*|"
                          r"\u043a\u043e\u0433\u0434\u0430 \u043e\u0442\u043a\u0440\u044b\u0442\w*|cuando (?:estaba |estuvo )?disponible|si disponible)\b|열렸|열린|오픈|가능할")
_PICKED = re.compile(r"\b(?:pick(?:ed|s)?|\u0432\u044b\u0431\u0440\u0430\w*|\u0431\u0440\u0430\u043b\w*|\u0432\u0437\u044f\w*|\u043f\u0438\u043a\w*|eligi\w*|seleccion\w*)\b|픽|선택")
_TIER = re.compile(r"(?<![a-z0-9_])(?:all_)?tier[ \u2010\u2011-]?1(?![a-z0-9_]|[.:]\d)|(?<!\d)1\s*(?:\ud2f0\uc5b4|\u7ea7\u8054\u8d5b|\u7d1a\u806f\u8cfd)|\u30c6\u30a3\u30a2\s*1(?!\d)")
_LEVEL = re.compile(
    r"(?:\b(?:level|\u0443\u0440\u043e\u0432[\u0435\u043d\u044f]\w*|\u0440\u0456\u0432\w*|nivel|niveau|stufe|poziom|seviye|c\u1ea5p|\u0645\u0633\u062a\u0648\u0649)|\ub808\ubca8|\u30ec\u30d9\u30eb|\u7b49\u7ea7)\s*(\d+)"
    r"(?!\d|[.:]\d)|(?<![\w.])(\d+)\s*(?:\ub808\ubca8|\u7ea7|\u7d1a)")
_FIVE_MIN = re.compile(
    r"(?<![\w.])5(?:[ -](?:min(?:ute)?s?|\u043c\u0438\u043d\w*|\u0445\u0432\w*|minut\w*|dakika\w*|ph\u00fat|\u062f\u0642\u0627\u0626\u0642)\b|\s*(?:\ubd84|\u5206))")
WIN_RATE = re.compile(
    r"win[ -]?rates?|\bwr\b|\u0432[\u0438\u0456]\u043d\u0440\u0435\u0439\u0442\w*|\uc2b9\ub960|\u80dc\u7387|\u52dd\u7387|(?:porcentaje de |tasa de )?victorias?|"
    r"(?:taux de )?victoires?|siegquote|sieg(?:es)?rate|\u0432\u0456\u0434\u0441\u043e\u0442\u043e\u043a \u043f\u0435\u0440\u0435\u043c\u043e\u0433|\u043f\u0440\u043e\u0446\u0435\u043d\u0442 \u043f\u043e\u0431\u0435\u0434|"
    r"(?:wsp\u00f3\u0142czynnik|wska\u017anik|odsetek) (?:zwyci\u0119stw|wygranych)|zwyci\u0119stwa|taxa de vit\u00f3rias?|"
    r"kazanma oran[\u0131i]\w*|galibiyet oran[\u0131i]\w*|t\u1ef7 l\u1ec7 th\u1eafng|\u0646\u0633\u0628\u0629 \u0627\u0644\u0641\u0648\u0632", re.I)
_PRESENCE = re.compile(
    r"\bpresence\b|\u043f\u0440\u0438\u0441\u0443\u0442\u0441\u0442\u0432\w*|\u043f\u0440\u0438\u0441\u0443\u0442\u043d\w*|\ud53d\ubc34(?:\uc728|\ub960)?|\ud53d/\ubc34|pick[ /-]?ban(?: rate)?|\u30d4\u30c3\u30af[\u30fb/]?\u30d0\u30f3(?:\u7387)?|"
    r"\u51fa\u573a\u7387|\u51fa\u5834\u7387|\u767b\u5834\u7387|\u51fa\u73fe\u7387|\u5b58\u5728\u611f|\u51fa\u7981\u7387|presencia|pr\u00e9sence|pr\u00e4senz|obecno\u015b[\u0107c]i?|presen\u00e7a|"
    r"varl\u0131k(?: oran[\u0131i])?|bulunma oran[\u0131i]|g\u00f6r\u00fclme oran[\u0131i]|se\u00e7ilme[ /-]yasaklanma oran[\u0131i]|hi\u1ec7n di\u1ec7n|\u0627\u0644\u062d\u0636\u0648\u0631", re.I)
_BAN_RATE = re.compile(
    r"(?<!pick/)(?<!pick-)(?<!pick )ban[ -]?rates?|banned rate|\u0431\u0430\u043d\u0440\u0435\u0439\u0442\w*|\u043f\u0440\u043e\u0446\u0435\u043d\u0442 \u0431\u0430\u043d\u043e\u0432|\u0432\u0456\u0434\u0441\u043e\u0442\u043e\u043a \u0431\u0430\u043d\u0456\u0432|"
    r"(?<!\ud53d)(?<!\ud53d/)\ubc34[\ub960\uc728]|(?<!\u30d4\u30c3\u30af)(?<!\u30d4\u30c3\u30af\u30fb)(?<!\u30d4\u30c3\u30af/)\u30d0\u30f3\u7387|\u7981\u7528\u7387|"
    r"tasa de baneos?|taux de bans?|bannrate|bannquote|wska\u017anik ban\u00f3w|taxa de banimento|"
    r"banlanma oran[\u0131i]|yasaklanma oran[\u0131i]|t\u1ef7 l\u1ec7 c\u1ea5m|\u0646\u0633\u0628\u0629 \u0627\u0644\u062d\u0638\u0631", re.I)
_LEAGUE = re.compile(r"(?<![a-z0-9])(?:lck|lec|lpl|lcs|lcp|lta|pcs|vcs|cblol|lla|msi|worlds)(?![a-z0-9])")
_LOCAL_LEAGUES = {
    "lck": r"\u043b\u043a\u043a|\u043a\u043e\u0440\u0435\u0439\u0441\u043a\w* \u043b\u0438\u0433|\ub864\ucc54\uc2a4|\u97e9\u56fd\u8054\u8d5b|\u97d3\u570b\u806f\u8cfd",
    "lpl": r"\u043b\u043f\u043b|\u043a\u0438\u0442\u0430\u0439\u0441\u043a\w* \u043b\u0438\u0433|\u4e2d\u56fd\u8054\u8d5b|\u4e2d\u570b\u806f\u8cfd",
    "lec": r"\u043b\u0435\u043a\b|\u0435\u0432\u0440\u043e\u043f\u0435\u0439\u0441\u043a\w* \u043b\u0438\u0433", "lcs": r"\u043b\u043a\u0441\b|\u0430\u043c\u0435\u0440\u0438\u043a\u0430\u043d\u0441\u043a\w* \u043b\u0438\u0433",
    "worlds": r"\u0447\u0435\u043c\u043f\u0438\u043e\u043d\u0430\u0442\w* \u043c\u0438\u0440\u0430|\u0447\u0435\u043c\u043f\u0456\u043e\u043d\u0430\u0442\w* \u0441\u0432\u0456\u0442\u0443|\uc6d4\uc988|\u4e16\u754c\u8d5b|\u4e16\u754c\u8cfd|mondiaux",
    "msi": r"\u043c\u0441\u0438\b|\u5b63\u4e2d\u8d5b|\u5b63\u4e2d\u8cfd",
}
_PATCH_NOUN = (r"(?:patch(?:es|a|u)?|parches?|versions?|\u043f\u0430\u0442\u0447\w*|\u0432\u0435\u0440\u0441\u0456\w*|\u0432\u0435\u0440\u0441\u0438\w*|yama\w*|"
               r"\ud328\uce58|\u30d1\u30c3\u30c1|\u7248\u672c|phi\u00ean b\u1ea3n|b\u1ea3n c\u1eadp nh\u1eadt|\u0627\u0644\u062a\u0635\u062d\u064a\u062d|\u0627\u0644\u0625\u0635\u062f\u0627\u0631)")
_PATCH = re.compile(
    rf"{_PATCH_NOUN}\s*v?(\d{{1,2}}\.\d{{1,2}})(?!\d|\.\d)|"
    rf"(?<![\d.])(\d{{1,2}}\.\d{{1,2}})\s*{_PATCH_NOUN}")
_LATEST = (r"(?:latest(?: in this edition)?|\u043f\u043e\u0441\u043b\u0435\u0434\u043d\w*(?: \u0432 \u044d\u0442\u043e\u0439 \u0440\u0435\u0434\u0430\u043a\u0446\u0438\u0438)?|"
           r"\u043e\u0441\u0442\u0430\u043d\u043d\w*(?: \u0443 \u0446\u0456\u0439 \u0440\u0435\u0434\u0430\u043a\u0446\u0456\u0457)?|\ucd5c\uc2e0(?: \ubc84\uc804)?|\u6700\u65b0|\u00faltim[oa]|dernier\w*|"
           r"aktuell\w*|najnowsz\w*|mais recente|son s\u00fcr\u00fcme|m\u1edbi nh\u1ea5t|\u0627\u0644\u0623\u062d\u062f\u062b|\u0623\u062d\u062f\u062b \u0625\u0635\u062f\u0627\u0631)")
_EVENTS = {
    "FIRST_SCUTTLE": r"scuttle|\u043a\u0440\u0430\u0431|바위 게",
    "DRAGON_SOUL": r"\b(?:soul point|\u0441\u043e\u0443\u043b \u043f\u043e\u0438\u043d\u0442)\b",

    "FIRST_DRAGON": r"drag[oó]n|drake|\u0434\u0440\u0430\u043a\u043e\u043d|드래곤|ドラゴン|小[龙龍]|drache|smok",
    "RIFT_HERALD": r"herald|\u0433\u0435\u0440[\u043e\u0430]\u043b\u044c\u0434|\u0432\u0456\u0441\u043d\u0438\u043a|전령|ヘラルド|先锋|先鋒|héraut|herold",
    "BARON_NASHOR": r"bar[oó]n|nashor|\u0431\u0430\u0440\u043e\u043d|바론|バロン|大[龙龍]",
    "VOIDGRUBS": r"(?:void ?)?grubs?|\u0433\u0440\u0430\u0431\u0441\u044b?|\u043b\u0438\u0447\u0438\u043d\u043a|\u043b\u0438\u0447\u0438\u043d\u043e\u043a|유충|ヴォイドグラブ|巢[虫蟲]|larv|maden|larw",
    "ATAKHAN": r"atakhan|\u0430\u0442\u0430\u0445\u0430\u043d|아타칸|アタカン|厄塔汗",
}
_CLOCK = re.compile(r"(?<!\d)\d{1,2}:\d{2}(?!\d)")
_CONJUNCTION = r"\s+(?:and|or|\u0438|\u0438\u043b\u0438|\u0456|\u0442\u0430|et|und|y|e|i|oraz|ve|\ubc0f|\uadf8\ub9ac\uace0|v\u00e0|\u0648)\s+"
_CLAUSE = re.compile(r"[!?;\u3002\u3001\n]|(?<!\w)[.]|[.](?!\w)|,(?!\d)|" + _CONJUNCTION, re.I)
_SENTENCE = re.compile(r"[!?;\u3002]|(?<!\w)[.]|[.](?!\w)|" + _CONJUNCTION)
_METRIC_BREAK = re.compile(r"(?<!\d),|,(?!\d)|(?<!pick)(?<!\ud53d)(?<!\u30d4\u30c3\u30af)/|(?<!\u30d4\u30c3\u30af)\u30fb|[|\u2014\u2013\u00b7\u3001]")
_OPPONENT = re.compile(
    r"\b(?:against|versus|\u043f\u0440\u043e\u0442\u0438\u0432|\u043f\u0440\u043e\u0442\u0438|contra|gegen|contre|przeciwko|przeciw|\u0111\u1ea5u v\u1edbi|g\u1eb7p|\u0636\u062f)\b|"
    r"(?<![a-z0-9])vs(?![a-z0-9])|\u5bf9\u9635|\u5c0d\u9663|\u514b\u5236|(?P<post>\uc0c1\ub300\ub85c|\uc0c1\ub300|\ub300\ube44|\u306b\u5bfe\u3057\u3066|\u306b\u5bfe\u3057|\u76f8\u624b\u306b|\u76f8\u624b\u306e|\bkar\u015f\u0131(?:s\u0131nda)?\b)|\u5bfe(?![\u9762\u8c61\u5fdc\u7b56])", re.I)


_MODEL = re.compile(r"(?<![a-z0-9])m0[1248](?![a-z0-9])")
_LADDER = re.compile(
    r"\b(?:solo[\s/-]?(?:q(?:ueue)?|duo)|(?<!top )(?<!top-)ranked(?: ladder)?|challenger|grand\s?master|master(?!\s+yi\b)|diamond|emerald|"
    r"\u0441\u043e\u043b[\u043e\u0430][ -]?(?:\u043a\u0443|\u043a\u044c\u044e|\u0434\u0443\u043e|\u0440\u0430\u043d\u0433)\w*|\u0447\u0435\u043b+\u0435\u043d\u0434\u0436\w*|(?:\u0433\u0440\u0430\u043d\u0434)?\u043c\u0430\u0441\u0442\u0435\u0440(?:\u0430|\u043e\u043c|\u0443|\u0435|\u043e\u0432)?(?!\s+(?:\u0439\u0438|\u0438|yi)\b)|\u0430\u043b\u043c\u0430\u0437\w*|\u0434\u0456\u0430\u043c\u0430\u043d\u0442\w*|\u0438\u0437\u0443\u043c\u0440\u0443\u0434\w*|\u0441\u043c\u0430\u0440\u0430\u0433\u0434\w*|"
    r"\u0440\u0435\u0439\u0442\u0438\u043d\u0433\u043e\u0432\w*|\u0440\u0430\u043d\u0433\u043e\u0432\w*|clasificatoria\w*|retador|(?:gran )?maestro|diamante?|esmeralda|classée?s?|"
    r"défi[ae]\w*|(?:grand )?maître|émeraude|rangliste\w*|herausforderer|(?:groß)?meister|diamant|smaragd|"
    r"rankingow\w*|pretendent|(?:arcy)?mistrz|diament|szmaragd|ranquead\w*|desafiante|(?:grão[ -])?mestre|"
    r"dereceli|meydan okuyan|(?:büyük )?ustalık|elmas|zümrüt)\b|"
    r"솔로\s?(?:랭크|랭|큐)|솔랭|챌린저|그랜드마스터|마스터(?!\s?이)|다이아|에메랄드|"
    r"单排|單排|单双排|排位|王者|宗师|大师|钻石|翡翠|ソロ(?:ランク|キュー)|チャレンジャー|マスター(?!・?イ)|ダイヤ|エメラルド")
_EVENT_SCOPE = re.compile(
    r"\b(?:worlds|msi|(?:semi[- ]?)?finals?|playoffs?|tournament|\u0444\u0438\u043d\u0430\u043b\w*|\u0444\u0456\u043d\u0430\u043b\w*|\u0442\u0443\u0440\u043d\u0438\u0440\w*|\u0442\u0443\u0440\u043d\u0456\u0440\w*|"
    r"mondial\w*|mundial\w*|finale\w*|turnier\w*|turniej\w*|finał\w*|torneo|tournoi|torneio|turnuva\w*)\b|"
    r"\u0447\u0435\u043c\u043f\u0438\u043e\u043d\u0430\u0442\w* \u043c\u0438\u0440\u0430|\u0447\u0435\u043c\u043f\u0456\u043e\u043d\u0430\u0442\w* \u0441\u0432\u0456\u0442\u0443|월즈|롤드컵|결승|世界赛|总决赛|決勝|决赛|ワールド")
_PLAYER_SCOPE = re.compile(
    r"faker|\u0444\u0435\u0439\u043a\u0435\u0440|\u0444\u0430\u043a\u0435\u0440|페이커|フェイカー|李相赫|\b(?:career|individual|player['’]?s?|\u0438\u0433\u0440\u043e\u043a\w*|\u0433\u0440\u0430\u0432\u0446\w*|"
    r"\u043a\u0430\u0440\u044c\u0435\u0440\w*|jugador\w*|joueur\w*|spieler\w*|gracz\w*|jogador\w*|oyuncu\w*)\b|선수|選手|选手|生涯|"
    r"\b(?!(?:what|who|how|where|when|which|let|it|lck|lpl|lec|lcp|lcs)['’])\w+['’]s\s+"
    r"(?!(?:win|presence|rate|stats|the|smoothed|historical|stage|pro|lck|lpl|lec|lcp|lcs|jungle|mid|top|bot|support)\b)\w+")
_SYNC_POLICY = re.compile(r"\b(?:riot|clash|team)\b.*(?:sync|\u0441\u0438\u043d\u0445\u0440\u043e\u043d|동기화)|(?:sync|\u0441\u0438\u043d\u0445\u0440\u043e\u043d|동기화).*\b(?:riot|clash|team)\b")
_SCOPE_TEXT = {
    # Unavailable forecast, ladder, patch, event and player. Keep user text out of refusals.
    "en": ("No live win probability", "Ranked ladder data unavailable", "Patch unavailable",
           "No event results", "No individual player records"),
    "ru": ("\u0412\u0435\u0440\u043e\u044f\u0442\u043d\u043e\u0441\u0442\u044c \u043f\u043e\u0431\u0435\u0434\u044b \u0432 \u0442\u0435\u043a\u0443\u0449\u0435\u043c \u043c\u0430\u0442\u0447\u0435 \u043d\u0435\u0434\u043e\u0441\u0442\u0443\u043f\u043d\u0430", "\u041d\u0435\u0442 \u0434\u0430\u043d\u043d\u044b\u0445 \u0440\u0435\u0439\u0442\u0438\u043d\u0433\u043e\u0432\u043e\u0439 \u043e\u0447\u0435\u0440\u0435\u0434\u0438",
           "\u041d\u0435\u0442 \u0434\u0430\u043d\u043d\u044b\u0445 \u043f\u043e \u043f\u0430\u0442\u0447\u0443", "\u041d\u0435\u0442 \u0441\u0442\u0430\u0442\u0438\u0441\u0442\u0438\u043a\u0438 \u0442\u0443\u0440\u043d\u0438\u0440\u0430", "\u041d\u0435\u0442 \u0441\u0442\u0430\u0442\u0438\u0441\u0442\u0438\u043a\u0438 \u043e\u0442\u0434\u0435\u043b\u044c\u043d\u043e\u0433\u043e \u0438\u0433\u0440\u043e\u043a\u0430"),
    "uk": ("\u0419\u043c\u043e\u0432\u0456\u0440\u043d\u0456\u0441\u0442\u044c \u043f\u0435\u0440\u0435\u043c\u043e\u0433\u0438 \u0432 \u043f\u043e\u0442\u043e\u0447\u043d\u043e\u043c\u0443 \u043c\u0430\u0442\u0447\u0456 \u043d\u0435\u0434\u043e\u0441\u0442\u0443\u043f\u043d\u0430", "\u041d\u0435\u043c\u0430\u0454 \u0434\u0430\u043d\u0438\u0445 \u0440\u0435\u0439\u0442\u0438\u043d\u0433\u043e\u0432\u043e\u0457 \u0447\u0435\u0440\u0433\u0438",
           "\u041d\u0435\u043c\u0430\u0454 \u0434\u0430\u043d\u0438\u0445 \u0434\u043b\u044f \u043f\u0430\u0442\u0447\u0430", "\u041d\u0435\u043c\u0430\u0454 \u0434\u0430\u043d\u0438\u0445 \u0442\u0443\u0440\u043d\u0456\u0440\u0443", "\u041d\u0435\u043c\u0430\u0454 \u0441\u0442\u0430\u0442\u0438\u0441\u0442\u0438\u043a\u0438 \u0433\u0440\u0430\u0432\u0446\u044f"),
    "ko": ("실시간 승리 확률을 예측할 수 없습니다", "랭크 통계 없음", "패치 데이터 없음", "대회 기록 없음", "선수별 기록 없음"),
    "es": ("Sin probabilidad de victoria en directo", "Sin datos de clasificatorias", "Parche sin datos",
           "Sin datos del torneo", "Sin estadísticas individuales"),
    "zh": ("暂无实时胜率预测", "暂无排位数据", "暂无版本数据", "暂无赛事数据", "暂无选手数据"),
    "ja": ("試合中の勝率予測はありません", "ランク戦のデータなし", "パッチのデータなし", "大会記録なし", "選手別データなし"),
    "de": ("Keine Live-Siegwahrscheinlichkeit", "Keine Ranglistendaten", "Keine Patchdaten",
           "Keine Turnierdaten", "Keine Spielerstatistik"),
    "fr": ("Aucune probabilité de victoire en direct", "Aucune donnée classée", "Patch sans données",
           "Aucun résultat du tournoi", "Aucune statistique individuelle"),
    "pl": ("Brak prognozy zwycięstwa na żywo", "Brak danych rankingowych", "Brak danych dla patcha",
           "Brak wyników turnieju", "Brak danych gracza"),
    "pt": ("Sem previsão de vitória ao vivo", "Sem dados das ranqueadas", "Patch sem dados",
           "Sem dados do torneio", "Sem dados individuais"),
    "tr": ("Canlı kazanma olasılığı yok", "Dereceli verileri yok", "Yama verileri yok",
           "Turnuva verileri yok", "Oyuncu verileri yok"),
}


def requested_versions(text):
    # Do not reinterpret a decimal cooldown vector or percentage as a patch.
    candidates = re.findall(r"(?<![\d./])[1-9]\d?\.\d{1,2}(?:\.\d{1,2})?(?!\d|\.\d|/|\s*(?:%|s\b))",
                            _PERCENT.sub("", normalize(text)))
    return list(dict.fromkeys(candidates))


@dataclass(frozen=True)
class ScopeRefusal:
    reply: str
    offer_meta: bool = False


def unavailable_scope(question, patch_status):
    """Resolve unsupported populations before consulting conversation or navigation hints."""
    text = normalize(question)
    forecast, ranked, patch, event, player = _SCOPE_TEXT[question_language(question)]
    reasons = []
    models = list(dict.fromkeys(m.upper() for m in _MODEL.findall(text)))
    if models or _FORECAST.search(text) or re.search(
            r"victory (?:odds|probability)|승률\s*예측|胜率预测|勝率予測|prawdopodobieństwo (?:wygranej|zwycięstwa)", text):
        reasons.append(" · ".join([*models, "MODEL_NOT_ADMITTED", forecast]))
    stats = WIN_RATE.search(text) or _PRESENCE.search(text) or _BAN_RATE.search(text) or re.search(
        r"\bstats?\b|statisti|\u0441\u0442\u0430\u0442\u0438\u0441\u0442|통계|统计|統計|estadíst|estatíst|statyst|istatistik", text)
    if _LADDER.search(text) and (stats or not _SYNC_POLICY.search(text)):
        tiers = [tier for tier in ("Challenger", "Grandmaster", "Master", "Diamond", "Emerald")
                 if re.search(r"\b" + tier.casefold() + r"\b", text)]
        reasons.append(" · ".join([ranked, *tiers, "SoloQ / Solo-Duo"]))
    named_event = re.search(r"worlds|\bmsi\b|\u0442\u0443\u0440\u043d\u0438\u0440|\u0442\u0443\u0440\u043d\u0456\u0440|월즈|롤드컵", text)
    if named_event or stats and (_EVENT_SCOPE.search(text) or re.search(r"\b(?:lta|pcs|vcs|cblol|lla)\b", text)):
        reasons.append(event + (" · Worlds" if "worlds" in text else ""))
    if re.search(r"\b(?:player(?:'s)? (?:match )?history|\u0438\u0441\u0442\u043e\u0440\u0438[\u044f\u044e\u0438] \u0438\u0433\u0440\u043e\u043a\u0430)\b", text) or stats and (_PLAYER_SCOPE.search(text) or re.search(
            r"\b[A-Z][\w-]+ (?:playing|piloting) [A-Z]\w+|\b[A-Z]\w+ on (?!LCK|LPL|LEC|LCP|LCS|Patch)[A-Z]\w+", question)):
        reasons.append(player + (" · Faker" if "faker" in text else ""))
    versions = requested_versions(text)
    if versions and (stats or re.search(_PATCH_NOUN + r"|\b(?:meta|matchups?|build)\b", text)
                     or any(re.fullmatch(r"\d\d\.\d\d(?:\.\d+)?", v) for v in versions)):
        status = patch_status(versions, bool(stats)) if len(versions) <= 2 else None
        if status != "available":
            if status == "empty" and not reasons and question_language(text) == "en" and re.search(r"\bmeta\b", text):
                return ScopeRefusal(f"Patch {versions[0]} · 0 matches. Full horizon is a different sample.", offer_meta=True)
            reasons.append(f"{patch} · " + ", ".join(versions[:2]))
    return ScopeRefusal(". ".join(reasons) + ".") if reasons else None


def matchup_patches(text):
    """Extract request bounds without treating a percentage or catalog build as a patch."""
    versions = re.findall(r"(?<![\d.])[1-9]\d?\.(?:0?[1-9]|[1-9]\d)(?!\d|\.\d)", _PERCENT.sub("", text))
    if not versions:
        return None, None
    return versions[0], None if re.search(_LATEST, text) else versions[-1]


MATCHUP = re.compile(r"\b(?:match[\s\-\u2010-\u2015\u2212]*ups?|\u043c\u0430\u0442\u0447[\s\-\u2010-\u2015\u2212]*[\u0430\u0443]\u043f\w*)\b", re.I)


def coordinated_matchup(text, mentions):
    """Only a comparison can make a conjunction mean opposing slots."""
    return (len(mentions) == 2 and mentions[0][1] != mentions[1][1]
            and (MATCHUP.search(text) or re.search(r"\b(?:compare|\u0441\u0440\u0430\u0432\u043d\u0438\w*|\u043f\u043e\u0440\u0456\u0432\u043d\u044f\u0439\w*)\b", text, re.I))
            and not re.search(r"\+|\b(?:duo|2[vx\u0445]2|together|lineup|comp(?:osition)?|package|allies|shared side|"
                              r"\u0432\u043c\u0435\u0441\u0442\u0435|\u0434\u0443\u043e|\u0441\u043e\u0441\u0442\u0430\u0432\w*|\u0441\u0432\u044f\u0437\u043a\w*|\u043f\u0430\u043a\u0435\u0442\w*|\u0440\u0430\u0437\u043e\u043c)\b", text, re.I)
            and re.search(r"\b(?:and|\u0438|\u0442\u0430)\b", text[mentions[0][0]:mentions[1][0]], re.I))


def matchup_sides(text, mentions):
    """Return ordered ally/enemy lists or reject an ambiguous directed relation."""
    relations = list(_OPPONENT.finditer(text))
    if not relations:
        if coordinated_matchup(text, mentions):
            return [mentions[0][1]], [mentions[1][1]]
        return [name for _, name in mentions], []
    if len(relations) != 1 or len(mentions) not in (2, 4):
        return None
    relation = relations[0]
    left = [name for pos, name in mentions if pos < relation.start()]
    right = [name for pos, name in mentions if pos >= relation.end()]
    if not left:
        # Prefix syntax must explicitly separate the opponent phrase (comma or Slavic possessor).
        comma = re.search(r"[,\u3001](?!\d)|\s+\u0443(?=\s+)", text[relation.end():])
        if not comma:
            return None
        boundary = relation.end() + comma.start()
        enemies = [name for pos, name in mentions if pos < boundary]
        allies = [name for pos, name in mentions if pos > boundary]
    elif relation["post"]:
        if not right:
            half = len(left) // 2
            if "+" in text[mentions[half - 1][0]:mentions[half][0]]:
                return None
            allies, enemies = left[:half], left[half:]
        elif (relation[0] == "\uc0c1\ub300\ub85c" and not re.search("[\uac00-\ud7a3]", _OPPONENT.sub("", text))
              and re.search(r"\b(?:top|jungle|mid|bottom|support)\s+has\b", text, re.I)):
            # Legacy English prose also uses a translated infix between Latin names.
            allies, enemies = left, right
        else:
            enemies, allies = left, right
    else:
        allies, enemies = left, right
    if len(allies) != len(enemies) or len(allies) not in (1, 2):
        return None
    return allies, enemies


_METRIC_ALIASES = {"smoothed_stage_wr_pct": "smoothed win rate", "presence_pct": "presence",
                   "ban_rate_pct": "ban rate"}
# Some languages use the same unit for a participant's games and the cohort total.
# The prefix and exact sample decide which reading is available.
_UNITS = {
    "matches": (r"matches|matchs?|\u043c\u0430\u0442\u0447(?:\u0430|\u0435\u0439|\u0456|\u0456\u0432|\u0430\u0445)?|partidos?|rencontres?|begegnungen|"
                r"mecz(?:e|y|\u00f3w|ach)?|partidas? disputadas|\u0645\u0628\u0627\u0631\u064a\u0627\u062a", r"\u573a\u6bd4\u8d5b|\u5834\u6bd4\u8cfd"),
    "games": (r"games?|\u0438\u0433\u0440(?:\u0430|\u044b|\u0443|\u0430\u0445)?|\u0456\u0433\u043e\u0440|\u0456\u0433\u0440(?:\u0438|\u0430\u0445)?|\u0433\u0440\u0438|partidas?|parties?|spiele?n?|"
              r"gry|grach|gier|gr|jogos?|oyun(?:da)?|ma\u00e7(?:ta)?|tr\u1eadn(?: \u0111\u1ea5u)?|\u0645\u0628\u0627\u0631\u0627\u0629|\u0623\u0644\u0639\u0627\u0628",
              r"\uacbd\uae30|\uac8c\uc784|\u8a66\u5408|\u30b2\u30fc\u30e0|\u573a|\u5834|\u5c40"),
    "wins": (r"wins?|\u043f\u043e\u0431\u0435\u0434\w*|\u043f\u0435\u0440\u0435\u043c\u043e\u0433\w*|victorias?|victoires?|siege?n?|zwyci\u0119stw\w*|vit\u00f3rias?|"
             r"galibiyet|th\u1eafng|\u0627\u0646\u062a\u0635\u0627\u0631\u0627\u062a", r"\uc2b9|\u52dd|\u80dc"),
    "bans": (r"bans?|\u0431\u0430\u043d(?:\u0430|\u043e\u0432|\u0438|\u0456\u0432)?|baneos?|bannissements?|banns?|ban\u00f3w|banimentos?|yasaklama|c\u1ea5m|\u062d\u0638\u0631",
             r"\ubc34|\u30d0\u30f3|\u7981\u7528"),
    "maps_analyzed": (r"maps?|\u043a\u0430\u0440\u0442(?:\u0430|\u044b|\u0438)?|mapas?|cartes?|karten?|mapy|mapach|harita|b\u1ea3n \u0111\u1ed3|\u062e\u0631\u0627\u0626\u0637",
                      r"\ub9f5|\uc138\ud2b8|\u30de\u30c3\u30d7|\u5730\u56fe|\u5730\u5716"),
}
_COUNT = re.compile(r"(?<![\d.,+\-a-z_])(\d+)\s*(?:" + "|".join(
    rf"(?P<{key}>(?<=\s)(?:{words})\b|{cjk})" for key, (words, cjk) in _UNITS.items()) + ")")
_SHARED_GAMES = re.compile(r"\uacbd\uae30|\u8a66\u5408|\u573a|\u5834|\u5c40|partidas?|parties?|spiele?n?|jogos?|ma\u00e7|tr\u1eadn(?: \u0111\u1ea5u)?|\u0645\u0628\u0627\u0631\u0627\u0629")
_HEADER = re.compile(
    r"\b(?:label|fictional|historical|tier one|sample|stage|horizon|total|across|in|of|pro|records?|data|"
    r"edition|cohort|leaguepedia|historisch\w*|historique\w*|hist\u00f3ric\w*|historyczn\w*|tarih[\u00eei]|ge\u00e7mi\u015f|ma\u00e7|kay\u0131tlar\u0131|"
    r"\u0438\u0441\u0442\u043e\u0440\u0438\u0447\u0435\u0441\u043a\w*|\u0456\u0441\u0442\u043e\u0440\u0438\u0447\u043d\w*|\u0434\u0430\u043d\u043d\w*|\u0434\u0430\u043d(?:\u0456|\u0438\u043c\u0438|\u0438\u0445)|\u0432\u0438\u0431\u0456\u0440\u043a\w*|\u0432\u044b\u0431\u043e\u0440\u043a\w*|\u0441\u0442\u0430\u0442\u0438\u0441\u0442\u0438\u043a\w*|\u043f\u0440\u043e|\u0441\u0446\u0435\u043d\w*|\u0432\u0441\u0435\u0433\u043e|\u0443\u0441\u044c\u043e\u0433\u043e|\u043f\u043e|\u0437\u0430|"
    r"datos|dados|registros?|donn\u00e9es|\u00e9chantillon|muestra|amostra|daten|rekorde|dane|pr\u00f3ba|verileri|toplam|"
    r"de|del|la|el|do|da|du|des|aus|der|z|t\u1ed5ng|d\u1eef li\u1ec7u|l\u1ecbch s\u1eed|\u0625\u062c\u0645\u0627\u0644\u064a|\u0628\u064a\u0627\u0646\u0627\u062a|\u062a\u0627\u0631\u064a\u062e\u064a\u0629)\b|"
    r"\uc5ed\ub300|\uacfc\uac70|\ub300\ud68c|\ud504\ub85c|\ubb34\ub300|\uacbd\uae30|\ud1b5\uacc4|\uae30\ub85d|\ub370\uc774\ud130|\ucd1d|\ud45c\ubcf8|\u904e\u53bb|\u516c\u5f0f\u6226|\u30d7\u30ed|\u30b9\u30c6\u30fc\u30b8|\u8a18\u9332|\u8a66\u5408|\u7d71\u8a08|\u30c7\u30fc\u30bf|\u5168|"
    r"\u5386\u53f2|\u6b77\u53f2|\u804c\u4e1a\u8d5b?|\u8077\u696d\u8cfd?|\u6570\u636e|\u7d00\u9304|\u8bb0\u5f55|\u8d5b\u4e8b|\u6bd4\u8d5b|\u5171|\u5408\u8ba1|\u306e|[\W_]")
_QUALIFIER = re.compile(
    r"\b(?:rate|horizon|smoothed|historical|stage|across|in|over|for|of|with|has|a|at|on|from|is|the|"
    r"\u043f\u0440\u043e-\u0441\u0446\u0435\u043d\u044b|\u043d\u0435 \u043f\u0440\u043e\u0433\u043d\u043e\u0437 \u043f\u043e\u0431\u0435\u0434\u044b|\u0441\u0433\u043b\u0430\u0436\u0435\u043d\u043d\w*|\u0437\u0433\u043b\u0430\u0434\u0436\u0435\u043d\w*|\u0438\u0441\u0442\u043e\u0440\u0438\u0447\u0435\u0441\u043a\w*|\u0456\u0441\u0442\u043e\u0440\u0438\u0447\u043d\w*|\u0437\u0430|\u0432|\u043d\u0430|\u043f\u043e|\u0438\u0437|\u0437|\u0443|\u0441|"
    r"suavizad[ao]|ajustad[ao]|liss\u00e9[es]*|gegl\u00e4ttet\w*|bereinigt\w*|wyg\u0142adzon\w*|"
    r"d\u00fczeltilmi\u015f|yumu\u015fat\u0131lm\u0131\u015f|dengelenmi\u015f|sahip|i\u00e7inde|\u00fczerinden|en|de|un|une|sur|des|bei|aus|\u00fcber|del|"
    r"w|z|em|nas|na|trong|\u0111i\u1ec1u ch\u1ec9nh|\u0641\u064a|\u0627\u0644\u0645\u0639\u062f\u0644)\b|"
    r"\ubcf4\uc815(?:\ub41c)?|\ud3c9\ud65c(?:\ud654)?|\uc5d0\uc11c|\uae30\uc900|\uc785\ub2c8\ub2e4|\uc774\ub2e4|\uc740|\ub294|\uc758|\ub85c|\u88dc\u6b63(?:\u5f8c)?|\u5e73\u6ed1(?:\u5316)?|\u4fee\u6b63|\u4e3a|\u70ba|"
    r"\u5728|\u4e2d|\u3067|\u306e|\u306f|\u304c|\u3067\u3059|[\W_]")
_SLOT = re.compile(r"(?<![a-z0-9_À-ž])(?:[qwer]|passive)(?![a-z0-9_À-ž])")
_FIELDS = {
    "attackrange": (r"attack ?range|\u0434\u0430\u043b\u044c\u043d\u043e\u0441\u0442\u044c \u0430\u0442\u0430\u043a[\u0438\u0456]|\u0440\u0430\u0434\u0438\u0443\u0441 \u0430\u0442\u0430\u043a\u0438|\u0434\u0430\u043b\u044c\u043d\u0456\u0441\u0442\u044c \u0430\u0442\u0430\u043a\u0438|\uacf5\uaca9 \uc0ac\uac70\ub9ac|\u901a\u5e38\u653b\u6483\u5c04\u7a0b|\u653b\u6483\u7bc4\u56f2|"
                    r"\u653b\u51fb\u8ddd\u79bb|\u653b\u51fb\u8303\u56f4|alcance de ataque|port\u00e9e d['\u2019]attaque|angriffsreichweite|zasi\u0119g ataku|"
                    r"sald\u0131r\u0131 menzili|t\u1ea7m \u0111\u00e1nh|\u0645\u062f\u0649 \u0627\u0644\u0647\u062c\u0648\u0645"),
    "movespeed": (r"move(?:ment)? ?speed|\u0441\u043a\u043e\u0440\u043e\u0441\u0442\u044c \u043f\u0435\u0440\u0435\u0434\u0432\u0438\u0436\u0435\u043d\u0438\u044f|\u0448\u0432\u0438\u0434\u043a\u0456\u0441\u0442\u044c (?:\u0440\u0443\u0445\u0443|\u043f\u0435\u0440\u0435\u0441\u0443\u0432\u0430\u043d\u043d\u044f)|\uc774\ub3d9 ?\uc18d\ub3c4|\u79fb\u52d5\u901f\u5ea6|"
                  r"\u79fb\u52a8\u901f\u5ea6|velocidad de movimiento|vitesse de d\u00e9placement|lauftempo|bewegungstempo|"
                  r"pr\u0119dko\u015b\u0107 ruchu|velocidade de movimento|hareket h\u0131z\u0131|t\u1ed1c \u0111\u1ed9 di chuy\u1ec3n|\u0633\u0631\u0639\u0629 \u0627\u0644\u062d\u0631\u0643\u0629"),
    "hp": r"hp|health|\u0437\u0434\u043e\u0440\u043e\u0432[\u044c'\u2019]?[\u0435\u044f]|\uccb4\ub825|\u4f53\u529b|\u751f\u547d\u503c|vida|salud|pv|points de vie|leben|lebenspunkte|\u017cycie|zdrowie|can|m\u00e1u|\u0627\u0644\u0635\u062d\u0629",
    "armor": r"armor|\u0431\u0440\u043e\u043d\u044f|\ubc29\uc5b4\ub825|\u7269\u7406\u9632\u5fa1|\u62a4\u7532|armadura|armure|r\u00fcstung|pancerz|z\u0131rh|gi\u00e1p|\u0627\u0644\u062f\u0631\u0639",
    "spellblock": (r"mr|spellblock|magic resist(?:ance)?|\u0441\u043e\u043f\u0440\u043e\u0442\u0438\u0432\u043b\u0435\u043d\u0438\u0435 \u043c\u0430\u0433\u0438\u0438|\u043e\u043f\u0456\u0440 \u043c\u0430\u0433\u0456\u0457|\ub9c8\ubc95 ?\uc800\ud56d\ub825|\u9b54\u6cd5\u9632\u5fa1|"
                   r"\u9b54\u6cd5\u6297\u6027|\u9b54\u6297|resistencia m\u00e1gica|r\u00e9sistance magique|magieresistenz|odporno\u015b\u0107 na magi\u0119|"
                   r"resist\u00eancia m\u00e1gica|b\u00fcy\u00fc direnci|kh\u00e1ng ph\u00e9p|\u0645\u0642\u0627\u0648\u0645\u0629 \u0627\u0644\u0633\u062d\u0631"),
    "cooldown": (r"cooldown|cd|\u043a\u0434|\u043f\u0435\u0440\u0435\u0437\u0430\u0440\u044f\u0434\u043a[\u0430\u0438]|\u043f\u0435\u0440\u0435\u0437\u0430\u0440\u044f\u0434\u0436\u0430\u043d\u043d\u044f|\u0432\u0456\u0434\u043a\u0430\u0442|\u043e\u0442\u043a\u0430\u0442|\ucfe8\ud0c0\uc784|\uc7ac\uc0ac\uc6a9 \ub300\uae30\uc2dc\uac04|"
                 r"\u30af\u30fc\u30eb\u30c0\u30a6\u30f3|\u51b7\u5374(?:\u65f6\u95f4)?|(?:tiempo de )?enfriamiento|(?:temps de )?recharge|abklingzeit|"
                 r"czas odnowienia|(?:tempo de )?recarga|bekleme s\u00fcresi|h\u1ed3i chi\u00eau|\u0648\u0642\u062a \u0627\u0644\u062a\u0647\u062f\u0626\u0629"),
    "range": r"range|\u0434\u0430\u043b\u044c\u043d\u043e\u0441\u0442\u044c|\u0434\u0430\u043b\u044c\u043d\u0456\u0441\u0442\u044c|\u0440\u0430\u0434\u0438\u0443\u0441|\u0440\u0430\u0434\u0456\u0443\u0441|\uc0ac\uac70\ub9ac|\ubc94\uc704|\u5c04\u7a0b|\u8303\u56f4|\u8ddd\u96e2|\u8ddd\u79bb|alcance|port\u00e9e|reichweite|zasi\u0119g|menzil[\u0131i]?|t\u1ea7m|\u0627\u0644\u0645\u062f\u0649",
}
_SECONDS = (r"(?:seconds?|secs?|s|\u0441|\u0441\u0435\u043a(?:\u0443\u043d\u0434\w*)?|\u0441\u0435\u043a\u0443\u043d\u0434\w*|\ucd08|\u79d2|segundos?|secondes?|sekunden?|"
            r"sekund\w*|sn|saniye|gi\u00e2y|\u062b\u0648\u0627\u0646)")
_RANK = r"(?:at |\u043d\u0430 |al |au |auf |no |w )?(?:rank|\u0440\u0430\u043d\u0433[\u0435\u0443\u0456]?|\u0440\u0456\u0432\u043d\u0456|\ub808\ubca8|\ub7ad\ud06c|\u30e9\u30f3\u30af|\u7b49\u7ea7|rango|rang|stufe|ranga|n\u00edvel|seviye|c\u1ea5p|\u0631\u062a\u0628\u0629)"
_VECTOR = r"\d+(?:[.,]\d+)?(?:/\d+(?:[.,]\d+)?)*"
_KIT_FIELD = re.compile(
    r"(?:(?<![a-z_])|(?<=[qwer])(?=[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7a3]))"
    r"(?:" + "|".join(rf"(?P<{key}>{words})" for key, words in _FIELDS.items()) + r")"
    r"(?:\uc740|\ub294|\uc774|\uac00|\u306f|\u304c|\u4e3a|\u70ba| is| of| de| est| ist| wynosi| \u00e9| \u0441\u043e\u0441\u0442\u0430\u0432\u043b\u044f\u0435\u0442)?\s*[:=\u2014]?\s*"
    rf"(?P<number>{_VECTOR})(?:\s*(?P<seconds>{_SECONDS}))?"
    rf"(?:\s*[(,]?\s*(?:{_RANK}\s*(?P<rank>[1-9])|(?P<ordinal>[1-9])\s*(?:\ub808\ubca8|\ub7ad\ud06c|\u7d1a|\u7ea7))\)?)?"
    r"(?![a-z0-9_/]|[.,]\d|\s*(?:ms|milliseconds?|\u043c\u0441|\u043c\u0438\u043b\u043b\u0438\u0441\u0435\u043a\u0443\u043d\u0434\w*)\b)")
_KIT_JOIN = re.compile(
    r"\b(?:has|is|a|an|of|with|and|its|un|une|base|\u0443|\u0438|\u0442\u0430|\u0438\u043c\u0435\u0435\u0442|\u043c\u0430\u0454|tiene|y|et|hat|und|ma|i|tem|e|ve|v\u00e0|\u0648)\b|"
    r"\uc740|\ub294|\uc774|\uac00|\uc758|\ubc0f|\uacfc|\uc640|\u306f|\u306e|\u3068|\u548c|\u53ca|\u7684|[^\w]")
_BARE_PATCH = re.compile(r"(?<![\w.])\d{1,2}\.\d{1,2}(?!\d|\.\d|\s*%)")
_DUOS = {"BOT_2V2": ("BOTTOM", "SUPPORT"), "MID_JGL_2V2": ("MIDDLE", "JUNGLE")}


# The right side recognizes a claim. Only the English source predicate on the
# left can substantiate it, and only within the named ability.
_MECHANICS = tuple((re.compile(source), re.compile(source + "|" + translations)) for source, translations in (
    (r"\bteleport(?:s|ing|ed)?\b", r"\u0442\u0435\u043b\u0435\u043f\u043e\u0440\u0442\w*"),
    (r"\bglobal\b", r"\u0433\u043b\u043e\u0431\u0430\u043b\u044c\w*|\uae00\ub85c\ubc8c|\uc804\uc5ed|\u30b0\u30ed\u30fc\u30d0\u30eb|\u5168\u57df|\u5168\u56fe|\u5168\u7403|global[es]*|weltweit|globaln\w*|k\u00fcresel"),
    (r"\bunstoppable\b", r"\u043d\u0435\u043e\u0441\u0442\u0430\u043d\u043e\u0432\w*|\u043d\u0435\u0441\u0442\u0440\u0438\u043c\u043d\w*|\uc800\uc9c0 \ubd88\uac00|\u30a2\u30f3\u30b9\u30c8\u30c3\u30d1\u30d6\u30eb|\u4e0d\u53ef\u963b\u6321|imparable|inarr\u00eatable|"
                         r"unaufhaltsam|niepowstrzym\w*|impar\u00e1vel|durdurulamaz"),
    (r"\bspell[ -]?shield\b|blocks? (?:a |one |a single )?(?:enemy )?(?:ability|spell)\b",
     r"\u0449\u0438\u0442 \u043e\u0442 (?:\u0437\u0430\u043a\u043b\u0438\u043d\u0430\u043d\u0438\u0439|\u0443\u043c\u0435\u043d\u0438\u0439)|\u0449\u0438\u0442 \u0432\u0456\u0434 \u0437\u0430\u043a\u043b\u0438\u043d\u0430\u043d\u044c|\uc8fc\ubb38 \ubcf4\ud638\ub9c9|\u30b9\u30da\u30eb\u30b7\u30fc\u30eb\u30c9|\u6cd5\u672f\u62a4\u76fe|escudo de hechizos|"
     r"bouclier antisorts|zauberschild|tarcza zakl\u0119\u0107|escudo de feiti\u00e7os|b\u00fcy\u00fc kalkan\u0131"),
    (r"anti[ -]?dash|(?:stop|block|prevent|interrupt)s? (?:all )?(?:enemy )?dash(?:es)?\b",
     r"\b(?:stop|block|prevent|interrupt)s? [\w ]{1,32}['’]s (?:eq|qe|dash|combo)\b|"
     r"(?:eq|qe|콤보)(?:를|을).{0,10}(?:막|차단|저지|멈)|"
     r"(?:\u043e\u0441\u0442\u0430\u043d\u0430\u0432\u043b|\u043e\u0441\u0442\u0430\u043d\u043e\u0432|\u0431\u043b\u043e\u043a\u0438\u0440|\u043f\u0440\u0435\u0440\u044b\u0432|\u043f\u0440\u0435\u0440\u0432\u0430|\u0437\u0443\u043f\u0438\u043d|\u043f\u0435\u0440\u0435\u0440\u0438\u0432\u0430|\u0431\u043b\u043e\u043a\u0443)\w*.{0,20}(?:(?:\u0440\u044b\u0432|\u0440\u0438\u0432)\u043e?\u043a|\u043a\u043e\u043c\u0431\u043e)|"
     r"\ub3cc\uc9c4.{0,10}(?:\ub9c9|\ucc28\ub2e8|\uc800\uc9c0|\uba48)|\u30c0\u30c3\u30b7\u30e5.{0,8}(?:\u6b62|\u9632|\u963b)|(?:\u963b\u6b62|\u6253\u65ad|\u963b\u6321).{0,6}(?:\u7a81\u8fdb|\u4f4d\u79fb)|"
     r"(?:detiene|bloque[ae]|arr\u00eate|interrompt|stoppt|blockiert|zatrzymuje|bloqueia|impede).{0,20}"
     r"(?:dash|desplazamiento|ru\u00e9e|sprint|szar\u017c|avan\u00e7o)|(?:at\u0131lma|hamle|dash).{0,12}(?:durdur|engelle)"),
    (r"\b(?:grant|give|provide)s? (?:global )?vision\b",
     r"(?:\u0434\u0430[\u0435\u0451]\u0442|\u0434\u0430\u0454|\u043f\u0440\u0435\u0434\u043e\u0441\u0442\u0430\u0432\u043b\u044f\u0435\u0442).{0,18}(?:\u043e\u0431\u0437\u043e\u0440|\u043e\u0433\u043b\u044f\u0434)|\uc2dc\uc57c.{0,5}(?:\uc81c\uacf5|\ubd80\uc5ec)|\u8996\u754c\u3092\u5f97|\u63d0\u4f9b\u89c6\u91ce|"
     r"(?:otorga|donne|gew\u00e4hrt|zapewnia|concede).{0,12}(?:visi\u00f3n|vision|sicht|wizj\u0119|vis\u00e3o)|g\u00f6r\u00fc\u015f sa\u011flar"),
    (r"\binvulnerab\w*", r"\u043d\u0435\u0443\u044f\u0437\u0432\u0438\u043c|\u043d\u0435\u0432\u0440\u0430\u0437\u043b\u0438\u0432|\ubb34\uc801|\u7121\u6575|\u65e0\u654c|invuln\u00e9rable|unverwundbar|niewra\u017cliw|invulner\u00e1vel|hasar almaz"),
    (r"\buntargetable\b", r"\u043d\u0435\u0434\u043e\u0441\u0442\u0443\u043f\w* \u0434\u043b\u044f \u0432\u044b\u0431\u043e\u0440\u0430|\u043d\u0435\u0432\u0440\u0430\u0437\u043b\u0438\u0432\w* \u0434\u043e \u0432\u0438\u0431\u043e\u0440\u0443|\ub300\uc0c1 \uc9c0\uc815 \ubd88\uac00|\u5bfe\u8c61\u6307\u5b9a\u4e0d\u53ef|\u65e0\u6cd5\u9009\u53d6|"
                          r"inalcanzable|inciblable|nicht anvisierbar|niemo\u017cliw\w* do obrania|inalvej\u00e1vel|hedef al\u0131namaz"),
    (r"\binvisible\b", r"\u043d\u0435\u0432\u0438\u0434\u0438\u043c|\u043d\u0435\u0432\u0438\u0434\u0438\u043c\u0456\u0441\u0442\u044c|\uc740\uc2e0|\u4e0d\u53ef\u8996|\u9690\u8eab|unsichtbar|niewidzial|invis\u00edvel|g\u00f6r\u00fcnmez"),
    (r"\bsilence[sd]?\b", r"\u0431\u0435\u0437\u043c\u043e\u043b\u0432|\u043c\u043e\u043b\u0447\u0430\u043d\u0438|\u043c\u043e\u0432\u0447\u0430\u043d|\uce68\ubb35|\u30b5\u30a4\u30ec\u30f3\u30b9|\u6c89\u9ed8|silenci|r\u00e9duit au silence|verstumm|ucisz|sustur"),
    (r"\bstun(?:s|ned|ning)?\b", r"\u043e\u0433\u043b\u0443\u0448|\u043f\u0440\u0438\u0433\u043e\u043b\u043e\u043c\u0448|\u043e\u0433\u043b\u0443\u0448\u0435\u043d|\u0441\u0442\u0430\u043d\u0438\u0442|\uae30\uc808|\u30b9\u30bf\u30f3|\u7729\u6655|\u6688\u7729|\u6655\u7729|aturd|\u00e9tourdi|bet\u00e4ub|"
                                r"og\u0142usz|atordoa|sersemlet|l\u00e0m cho\u00e1ng|\u064a\u0635\u0639\u0642"),
    (r"\broot(?:s|ed|ing)?\b", r"\u043e\u0431\u0435\u0437\u0434\u0432\u0438\u0436|\u0437\u043d\u0435\u0440\u0443\u0445\u043e\u043c|(?:^|\W)\u0440\u0443\u0442(?:\u0438\u0442|\u044f\u0442|\u0438\u0442\u044c|\u0430|\u043e\u043c)?\b|\u0441\u043a\u043e\u0432\u0443\u0454|\uc18d\ubc15|\u30b9\u30cd\u30a2|\u79fb\u52d5\u4e0d\u80fd|"
                             r"\u7981\u9522|\u5b9a\u8eab|\u675f\u7f1a|inmoviliz|enra\u00edz|immobilis|festhalt|h\u00e4lt .{0,15}fest|verwurzel|"
                             r"unieruch|imobiliz|enraiz|sabitler|hareketsiz|tr\u00f3i|\u064a\u062b\u0628\u062a"),
))
_WINDOW = re.compile(
    r"\b(?:trade|combo) windows?\b|\u043e\u043a\u043d[\u043e\u0430] (?:\u0434\u043b\u044f )?(?:\u0440\u0430\u0437\u043c\u0435\u043d\u0430|\u043a\u043e\u043c\u0431\u043e|\u0442\u0440\u0435\u0439\u0434\u0430)|\u0432\u0456\u043a\u043d\u043e (?:\u0434\u043b\u044f )?(?:\u0440\u043e\u0437\u043c\u0456\u043d\u0443|\u043a\u043e\u043c\u0431\u043e)|"
    r"(?:\ub51c\uad50\ud658|\ucf64\ubcf4) \ud0c0\uc774\ubc0d|(?:\u30c8\u30ec\u30fc\u30c9|\u30b3\u30f3\u30dc)(?:\u30a6\u30a3\u30f3\u30c9\u30a6|\u30bf\u30a4\u30df\u30f3\u30b0)|(?:\u6362\u8840|\u8fde\u62db)\u7a97\u53e3|"
    r"ventana de (?:intercambio|combo)|fen\u00eatre (?:de |d['\u2019])(?:\u00e9change|combo)|(?:trade|kombo|combo)[ -]?fenster|"
    r"okno (?:wymiany|kombinacji|combo)|janela de (?:troca|combo)|(?:takas|kombo) (?:penceresi|zaman\u0131)")
_CONDITION = re.compile(
    r"\b(?:if|unless|when|check|confirm|verify|could|can|may|might|only|cannot|not|terrain|wall|"
    r"\u0435\u0441\u043b\u0438|\u043f\u0440\u0438|\u043c\u043e\u0436\u0435\u0442|\u043c\u043e\u0433\u0443\u0442|\u0442\u043e\u043b\u044c\u043a\u043e|\u043f\u0440\u043e\u0432\u0435\u0440\w*|\u0441\u0442\u0435\u043d\w*|\u044f\u043a\u0449\u043e|\u043c\u043e\u0436\u0435|\u0442\u0456\u043b\u044c\u043a\u0438|\u0441\u0442\u0456\u043d\w*|\u043f\u0435\u0440\u0435\u0432\u0456\u0440\w*|si|puede|solo|muro|pared|"
    r"peut|seulement|mur|wenn|kann|nur|wand|mauer|je\u015bli|mo\u017ce|tylko|\u015bcian\w*|se|pode|apenas|parede|"
    r"e\u011fer|durumunda|sadece|duvar\w*|n\u1ebfu|c\u00f3 th\u1ec3|\u0625\u0630\u0627)\b|(?:a|e)bilir|(?:\u0131|i)rsa|\uba74|\ub54c|\uc218 \uc788|\ub9cc|\ubcbd|\ud655\uc778|"
    r"\u5834\u5408|\u306a\u3089|\u3068\u304d|\u3067\u304d\u308b|\u58c1|\u78ba\u8a8d|\u5982\u679c|\u82e5|\u5f53|\u65f6|\u53ef\u4ee5|\u53ea\u6709|\u5899|\u786e\u8ba4")
_ABSOLUTE = re.compile(
    r"\b(?:always|guarantee\w*|unconditionally|\u0432\u0441\u0435\u0433\u0434\u0430|\u0433\u0430\u0440\u0430\u043d\u0442\u0438\u0440\w*|\u0437\u0430\u0432\u0436\u0434\u0438|\u0433\u0430\u0440\u0430\u043d\u0442\u043e\u0432\u0430\u043d\w*|siempre|toujours|"
    r"immer|zawsze|sempre|her zaman|kesinlikle)\b|\ud56d\uc0c1|\ubb34\uc870\uac74|\ubc18\ub4dc\uc2dc|\u5fc5\u305a|\u5e38\u306b|\u4e00\u5b9a|\u603b\u662f|\u5fc5\u5b9a")
_KIT_SENTENCE = re.compile(r"[!?;\u3002\n]|[.](?!\w)")
_KIT_SUBCLAUSE = re.compile(
    r",\s*(?:while|whereas|which|that can|allowing|enabling|letting|helping|negating|interrupting|\u0430|\u0447\u0442\u043e|\u0449\u043e|mentre|pendant que|w\u00e4hrend|"
    r"mientras que|podczas gdy|enquanto|ise)\b|\ubc18\uba74|\u4e00\u65b9|\u800c|\u3057\u3066(?=[^\u3001]{0,8}[qwer])|\u304c(?=[^\u3001]{0,8}[qwer])")
_ABILITY_ANAPHORA = re.compile(
    r"^\s*(?:this ability|that ability|the ability|this spell|it\b|"
    r"\u0441\u043f\u043e\u0441\u043e\u0431\u043d\u043e\u0441\u0442\u044c|\u044d\u0442\u0430 \u0441\u043f\u043e\u0441\u043e\u0431\u043d\u043e\u0441\u0442\u044c|\u044d\u0442\u043e \u0443\u043c\u0435\u043d\u0438\u0435|\u0443\u043c\u0435\u043d\u0438\u0435|"
    r"\u0446\u044f \u0437\u0434\u0456\u0431\u043d\u0456\u0441\u0442\u044c|\u0437\u0434\u0456\u0431\u043d\u0456\u0441\u0442\u044c|\uc774 \uc2a4\ud0ac|\ud574\ub2f9 \uc2a4\ud0ac|\u3053\u306e\u30b9\u30ad\u30eb|\u8be5\u6280\u80fd)")
_COUNTER_TARGET = re.compile(r"\b(?:counter(?:pick)? (?:to|for|against)|against|vs|\u043f\u0440\u043e\u0442\u0438\u0432\u043e\u0434\u0435\u0439\u0441\u0442\u0432\w*|\u043a\u043e\u043d\u0442\u0440\u0438\u0442|\u043f\u0440\u043e\u0442\u0438\u0432|\u043f\u0440\u043e\u0442\u0438)\b")


# General performance and tier conclusions have no typed support in the catalog.
# Treat them as claims even when they omit "patch", have a negation or follow a true clause.
_QUALITATIVE = re.compile(
    r"\b(?:[sabcdef][+-]?[- ]?tier|tier[- ]?[sabcdef]|top[- ]tier|god[- ]tier|meta[- ]defining|"
    r"dominat\w*|outperform\w*|overpowered|unstoppable|must[- ](?:pick|ban)|broken|"
    r"faster|slower|quicker|harder|tankier|squishier|stronger|weaker|weakened|strengthened|"
    r"more durable|less durable|tougher|beefier|outclasses|improved|worse|superior|"
    r"(?:packs?|deliver[s]?) (?:a )?(?:bigger punch|heavier hits)|harder to kill|"
    r"(?:clear|attack|swing|hit|move)s? (?:much |far )?(?:quicker|more swiftly|at greater speed)|"
    r"best in (?:slot|class)|top of the meta|tier[- ]?one pick|defin(?:es|ing) the meta|"
    r"buffed|nerfed|buffs?|nerfs?|buffing|nerfing|s[+ ]?[- ]?tier|more quickly|at a higher rate|"
    r"(?:clear|attacks?|autos?|swings?|moves?) (?:much |a lot )?(?:more frequently|more rapidly|more often)|"
    r"(?:more|less|extra|additional|greater|better) (?:base )?(?:armor|armour|mr|magic resistance|health|mana)|"
    r"(?:more|less|extra|better|bonus|additional|worse|greater|reduced|enhanced|boosted) "
    r"(?:\w+ ){0,2}(?:clear|damage|speed|power|durability|defense|defence|survivability|burst|dps|resilience)|"
    r"(?:damage|speed|clear|dps|durability|resistances?) (?:up|down|rose|improved|doubled|boost)|"
    r"(?:speed|damage|power|durability) (?:boost|buff)|hits like a truck|attacks? more often)\b")
_COMPLETION = re.compile(
    r"\b(?:(?:created|prepared|generated|rendered|built|finished|completed|drafted|provided|attached|delivered|produced|compiled|"
    r"here(?: is| are|['’]s)|below (?:is|are))\b[^.!?\n]{0,100}?\b"
    r"(?P<item>table|brief|checklist|card|comparison|lineup|report|plan|tasks?)s?|"
    r"(?P<ready>table|brief|checklist|card|comparison|lineup|plan|tasks?)s? (?:is |are |has been )?"
    r"(?:ready|created|generated|prepared|rendered|completed)|"
    r"(?P<effect>opened|added|navigated|loaded|applied|updated|saved|activated|staged|copied|switched|"
    r"created|prepared|rendered|generated|made the change|built the|showing in|displayed|"
    r"issued|revoked|removed|undone|reverted|changed your|set the filter|filtered the pool))\b")


def unsupported_performance(text):
    return bool(_QUALITATIVE.search(normalize(text).replace("‑", "-").replace("–", "-")))


def unsupported_completion(text, *, has_brief=False, has_custom_brief=False):
    # A delivered artifact never acknowledges an external action. For mixed
    # layouts callers can narrow the permitted nouns to the actual block kinds.
    allowed = {"brief"} if has_brief or has_custom_brief else set()
    if has_custom_brief:
        allowed.update({"table", "comparison", "checklist", "card"} if has_custom_brief is True else has_custom_brief)
    text = normalize(text).replace("no brief issued", "no brief")
    return any((m["item"] or m["ready"]) not in allowed
               for m in _COMPLETION.finditer(text) if not m["effect"] or
               re.search(r"\b(?:i|we|i.ve|we.ve|already|just|now|successfully|has been|have been|was|is|"
                         r"have|workspace|draft|forge|view|plan|picks?|tasks?|filters?)\b", text)
               or m.start() == 0)


_PATCH_CLAIM = re.compile(
    r"\b(?:buff(?:ed|s)?|nerf(?:ed|s)?|(?:stat |patch )?changes?|changed|unchanged|tuning|adjustments?|"
    r"(?:armor|mr|magic resist) growth|(?:benefit|gain|profit|improve|stronger|weaker)\w*.{0,36}patch|"
    r"patch.{0,36}(?:benefit|improve|strengthen|weaken)\w*)\b|"
    r"\u0431\u0430\u0444\w*|\u043d\u0435\u0440\u0444\w*|\u0443\u0441\u0438\u043b\w*|\u043e\u0441\u043b\u0430\u0431\w*|\u0438\u0437\u043c\u0435\u043d\u0435\u043d\u0438\w*|\u0437\u043c\u0456\u043d\w*|버프|너프|상향|하향|변경")
_PATCH_SEPARATOR = re.compile(r"[,](?!\d)|\b(?:and|but|while|whereas|\u0430|\u043d\u043e|\u043f\u0440\u0438 \u044d\u0442\u043e\u043c)\b")
_UP = r"gained|increased|raised|higher|grew|rose|gains?|increases?|went up|\u0432\u044b\u0440\w*|\u0443\u0432\u0435\u043b\u0438\u0447\w*"
_DOWN = r"lost|decreased|reduced|lowered|lower|fell|dropped|loses|decreases?|went down|\u0441\u043d\u0438\u0437\w*|\u0443\u043c\u0435\u043d\u044c\u0448\w*"
_PATCH_DIRECTION = re.compile(rf"\b(?:(?P<increase>{_UP})|(?P<decrease>{_DOWN}))\b")
_UNCHANGED = re.compile(
    r"(?:unchanged|no (?:cached )?(?:stat |patch )?changes?|not (?:been )?changed|"
    r"\u0431\u0435\u0437 \u0438\u0437\u043c\u0435\u043d\u0435\u043d\u0438\u0439|\u043d\u0435\u0442 \u0438\u0437\u043c\u0435\u043d\u0435\u043d\u0438\u0439|변경 없음)")
_STAT_NAMES = {
    "armor": ("armor", "armour"), "spellblock": ("mr", "magic resist", "magic resistance"),
    "mp": ("mana", "mp"), "hp": ("health", "hp"), "movespeed": ("movement speed", "move speed"),
    "attackrange": ("attack range",), "attackdamage": ("attack damage", "ad"), "attackspeed": ("attack speed",),
}


def _patch_fields(champion):
    """Index only measured changes. Equal ranks do not imply mixed direction."""
    fields = {}
    for item in champion["changes"]:
        field = item["field"].casefold()
        before, after = (str(item[key]) for key in ("before", "after"))
        if not all(re.fullmatch(r"\d+(?:\.\d+)?(?:/\d+(?:\.\d+)?)*", v) for v in (before, after)):
            continue
        left, right = before.split("/"), after.split("/")
        if len(left) != len(right):
            continue
        signs = {"increase" if Decimal(a) < Decimal(b) else "decrease"
                 for a, b in zip(left, right) if Decimal(a) != Decimal(b)}
        if not signs:
            continue
        direction = next(iter(signs)) if len(signs) == 1 else "mixed"
        names = {field, field.replace("_burn", "").replace("_", " ").replace(".", " ")}
        growth = field.endswith("_per_level")
        for name in _STAT_NAMES.get(field.removesuffix("_per_level"), ()):
            for suffix in ((" growth", " per level") if growth else ("",)):
                names.add(name + suffix)
            if not growth:
                names.add("base " + name)
        if field == "armor_per_level":
            names.add("\u043f\u0440\u0438\u0440\u043e\u0441\u0442 \u0431\u0440\u043e\u043d\u0438")
        for name in names:
            fields[name] = (direction, before, after)
    return fields


def _patch_delta(body, fields, inherited):
    """Accept a single exact field and an ordered pair or supported direction."""
    direction = _PATCH_DIRECTION.search(body)
    if direction:
        body = body[:direction.start()] + body[direction.end():]
    body = re.sub(r"\b(?:was|has|been|is|changed|from)\b", " ", body)
    body = " ".join(body.split()).strip(" ·:")
    for field, (actual, before, after) in fields.items():
        if not body.startswith(field):
            continue
        pair = body[len(field):].strip(" :")
        if pair:
            values = re.split(r"\s+(?:to|→|->)\s+", pair)
            if len(values) != 2 or not all(re.fullmatch(r"\d+(?:\.\d+)?(?:/\d+(?:\.\d+)?)*", v) for v in values):
                continue
            if any(list(map(Decimal, source.split("/"))) != list(map(Decimal, claimed.split("/")))
                   for source, claimed in zip((before, after), values)):
                continue
        stated = direction.lastgroup if direction else (None if pair else inherited)
        if stated == actual or not stated and pair:
            return actual
    return None


def objective_events(text):
    text = re.sub(r"\bdata dragon\b", "", text, flags=re.I)
    text, elder = re.subn(r"\b(?:elder(?: dragon)?|\u044d\u043b\u0434\u0435\u0440|\u0441\u0442\u0430\u0440\u0448\w* \u0434\u0440\u0430\u043a\u043e\u043d)\b", "", text, flags=re.I)
    if elder:
        yield "ELDER_DRAGON"
    text, second = re.subn(r"\b(?:second|2nd) (?:drake|dragon)\b", "", text, flags=re.I)
    if second:
        yield "SECOND_DRAGON"
    for event, pattern in _EVENTS.items():
        if re.search(pattern, text, re.I):
            yield event


def _decimal(token):
    return Decimal(token.strip("% ").replace(",", "."))


@dataclass(frozen=True)
class RateFact:
    # Ordered groups of name/ID aliases, one group per participant.
    entities: tuple[frozenset[str], ...]
    role: str | None
    metric: str
    value: Decimal
    games: int | None = None


class FactRegistry:
    """Only structured stage, scouting and tactical records can authorize a claim."""

    def __init__(self, facts):
        self.facts = facts
        self.counts = []
        self.rates: list[RateFact] = []
        self.clocks = set()
        self.workspace_clocks = set()
        workspace = facts.get("workspace", {})
        replay = workspace.get("replay") or {}
        for ms in [replay.get("cursor_game_ms"), *(n.get("game_ms") for n in workspace.get("current_map_notes", []))]:
            if isinstance(ms, int) and ms >= 0:
                self.workspace_clocks.add(f"{ms // 60000:02d}:{ms // 1000 % 60:02d}")
        meta = facts.get("meta", {})
        league = meta.get("league")
        self.meta_league = league.upper() if league and league != "ALL_TIER1" else None
        horizon = meta.get("horizon", {})
        self.meta_horizon = (horizon.get("effective_from_patch"), horizon.get("to_patch"))
        self.meta_selected_patch = meta.get("selected_patch") if meta.get("patch_matches", 1) else None
        self.workspace_patch = workspace.get("patch") or workspace.get("patch_id")
        self.scouting_teams = set()
        self.scouting_maps = {}
        self.scouting_bans = []
        self.game_picks = []
        catalog = facts.get("catalog", {})
        self.punctuated_names = {}

        def aliases(cid, name=None):
            forms = alias_forms(cid, name or catalog.get(cid))
            if name and catalog.get(cid) and catalog[cid] != name:
                forms |= alias_forms(cid, catalog[cid])
            if cid:
                # Protect internal separators such as the period in Dr. Mundo
                # and the middle dot in a Japanese name before clause splitting.
                for form in forms:
                    if ". " in form or "\u30fb" in form:
                        self.punctuated_names[form] = normalize(cid)
            return forms

        kits = facts.get("reference_only", {}).get("kits", {})
        self.kit_names = {alias: kit for cid, kit in kits.items() for alias in aliases(cid)}

        def counts(entities, role, row):
            for key in ("games", "wins", "bans", "maps_analyzed", "lane_delta_15m_avg"):
                if row.get(key) is not None:
                    self.counts.append((entities, role, key, row[key]))

        def add(entities, role, metric, token, games=None):
            if all(entities) and isinstance(token, str) and _PERCENT.fullmatch(token):
                self.rates.append(RateFact(entities, role, metric, _decimal(token), games))

        for role, rows in facts.get("meta_by_role", {}).items():
            for row in rows:
                subject = (aliases(row.get("champion_id"), row.get("name")),)
                counts(subject, role, row)
                add(subject, role, "ban_rate", row.get("ban_rate_pct"), row.get("games"))
                add(subject, role, "presence", row.get("presence_pct"), row.get("games"))
                add(subject, role, "win_rate", row.get("smoothed_stage_wr_pct"), row.get("games"))
        for row in facts.get("matchup_context", []):
            sides = row.get("ally_champions", [row.get("champion")]) + row.get("enemy_champions", [row.get("other")])
            subject = tuple(aliases(cid) for cid in sides)
            counts(subject, row.get("role"), row)
            add(subject, row.get("role"), "win_rate", row.get("smoothed_stage_wr_pct"), row.get("games"))

        def scout(data, team=None):
            if isinstance(data, list):
                for item in data:
                    scout(item, team)
            elif isinstance(data, dict):
                team = data.get("team_name", team)
                if team:
                    team_names = alias_forms(team, teams=True)
                    self.scouting_teams.update(team_names)
                    if data.get("team_name"):
                        self.scouting_maps[team_names] = data.get("maps_analyzed")
                        for role, leaders in data.get("role_leaders", {}).items():
                            for leader in leaders:
                                counts((team_names, aliases(leader.get("champion_id"), leader["name"])), role, leader)
                        for direction in ("by", "against"):
                            for ban in data.get(f"most_banned_{direction}_team", []):
                                subject = aliases(ban.get("champion_id"), ban["name"])
                                self.scouting_bans.append((team_names, subject, direction, ban["count"]))
                        for pick in data.get("game_picks", []):
                            self.game_picks.append((team_names, aliases(pick.get("champion_id"), pick["name"]), pick))
                for key, item in data.items():
                    if key.endswith("_pct") and team:
                        metric = "win_rate" if key.endswith(("wr_pct", "win_rate_pct")) else key[:-4]
                        if metric == "pick_ban":
                            metric = "presence"
                        add((team_names,), None, metric, item)
                    elif isinstance(item, (dict, list)):
                        scout(item, team)

        scout(facts.get("scouting"))
        self.names = self.scouting_teams | {s for rate in self.rates for group in rate.entities for s in group}
        for _, names, *_ in self.scouting_bans + self.game_picks:
            self.names.update(names)
        self.names.update(self.kit_names)
        self.names.update(name for groups, *_ in self.counts for group in groups for name in group)
        for cid in catalog:
            self.names.update(aliases(cid))
        for name in workspace.get("teams", {}).values():
            self.names.update(alias_forms(name, teams=True))
        self.name_pattern = alias_pattern(frozenset(self.names))
        self.other_metrics = {row.metric for row in self.rates} - {"presence", "win_rate", "ban_rate"}
        for window in facts.get("tactical_reference", {}).get("windows", []):
            for token in _CLOCK.findall(window["timing"]):
                self.clocks.add((window["event"], token))
            if _CLOCK.fullmatch(window["timing"]):
                continue
            for token in re.findall(r"set spawn to (\d\d:\d\d)", window.get("note", "")):
                self.clocks.add((window["event"], token))

    def _strip_horizon(self, text):
        first, last = self.meta_horizon
        if not first or first == last:
            return text
        start = re.escape(first)
        end = re.escape(last) if last else _LATEST
        noun = rf"(?:{_PATCH_NOUN}\s*)?"
        # Consume both endpoints together. The start of an open interval alone
        # can never justify a single-patch statistic.
        span = (
            rf"(?<![\d.])(?:(?:from|\u0441|\u043e\u0442|\u0437|\u0432\u0456\u0434|desde|del|de|du|von|od|do|t\u1eeb|\u0645\u0646)\s+|\u4ece|\u5f9e)?"
            rf"{noun}v?{start}(?!\d|\.\d)\s*{noun}"
            rf"(?:to|through|until|[-\u2013\u2014~]|\u0434\u043e|\u043f\u043e|al|a|au|\u00e0|bis|do|ao|at\u00e9|\u0111\u1ebfn|\u0625\u0644\u0649|\u062d\u062a\u0649|"
            rf"\ubd80\ud130|\u304b\u3089|\u81f3|\u5230|(?:yama)?s\u0131ndan|['\u2019]?(?:dan|den))\s*"
            rf"{noun}v?{end}(?!\d|\.\d)\s*{noun}"
        )
        text = re.sub(span, "horizon ", text)
        if not last:
            # An explicit start can denote an open interval. Bare patch labels cannot.
            text = re.sub(rf"\b(?:\u043e\u0442|\u0441|\u0437|\u0432\u0456\u0434) \u043f\u0430\u0442\u0447\w*\s+{start}(?!\d|\.\d|\s*(?:[-–—]|\u0434\u043e|\u043f\u043e)\s*\d)", "horizon ", text)
        return text

    def _patches_match(self, text, *, allow_workspace=False):
        # Verified decimal cooldowns and percentages are not patch labels.
        remaining = self._strip_horizon(self._mask_kit(_PERCENT.sub("rate", text)))
        patches = [a or b for a, b in _PATCH.findall(remaining)]
        for patch in patches + _BARE_PATCH.findall(_PATCH.sub("", remaining)):
            if allow_workspace and self.workspace_patch and patch == self.workspace_patch.casefold():
                continue
            if (patch != self.meta_selected_patch
                    or any(self.meta_horizon) and self.meta_horizon != (patch, patch)):
                return False
        return True

    def _scope_matches(self, text, *, allow_workspace=True):
        leagues = set(_LEAGUE.findall(text))
        leagues.update(code for code, cue in _LOCAL_LEAGUES.items() if re.search(cue, text))
        if any(code.upper() != self.meta_league for code in leagues) or _FORBIDDEN.search(text):
            return False
        return self._patches_match(text, allow_workspace=allow_workspace)

    def _subjects(self, clause):
        """Resolve the grammatical sides before a conjunction can detach the metric."""
        clause = normalize(clause)
        mentions = [(m.start(), m[0]) for m in self.name_pattern.finditer(clause)] if self.name_pattern else []
        sides = matchup_sides(clause, mentions)
        return sides[0] + sides[1] if sides else None

    @staticmethod
    def _matches(entities, role, names, roles):
        lanes = _DUOS.get(role, (role,))
        return (len(names) == len(entities) and all(r in lanes for r in roles)
                and all(name in group for name, group in zip(names, entities)))

    def _sentence_kit_anchor(self, sentence):
        """Return (owner, slot) only when a sentence introduces one unambiguous champion ability."""
        slots = list(_SLOT.finditer(sentence))
        if len({m[0] for m in slots}) != 1:
            return None
        slot = slots[0][0]
        before = sentence[:slots[0].start()]
        owners = self._names(before)
        if not owners:
            owner = self._slot_owner(sentence, slots[0])
            return (owner, slot) if owner else None
        unique = list(dict.fromkeys(owners))
        if len(unique) == 1:
            return unique[0], slot
        # Counter sentence: "Poppy counters Jarvan IV through Steadfast Presence (W)".
        if len(unique) == 2 and _COUNTER_TARGET.search(before):
            first = unique[0]
            kit = self.kit_names.get(first, {})
            entry = kit.get("passive", {}) if slot == "passive" else kit.get("spells", kit).get(slot.upper(), {})
            spell_name = normalize(entry.get("name", ""))
            if spell_name and spell_name in before:
                return first, slot
            if re.search(r"\b(?:her|his|\u0435[\u0435\u0451]|\u0435\u0433\u043e|\u0457\u0457|\u0439\u043e\u0433\u043e)\b", before):
                return first, slot
        return None

    def _slot_owner(self, clause, marker):
        """A prefix slot must immediately introduce its owner, never a later subject."""
        tail = clause[marker.end():]
        link = re.match(r"\s+(?:(?:of|de|von|\u0443)\s+)?", tail)
        if link and self.name_pattern and (name := self.name_pattern.match(tail, link.end())):
            return name[0]
        return None

    def supported_mechanics(self, text):
        prev_anchor = None
        for sentence in _KIT_SENTENCE.split(normalize(text)):
            carried_owner = None
            for idx, clause in enumerate(_KIT_SUBCLAUSE.split(sentence)):
                if _WINDOW.search(clause) and (_ABSOLUTE.search(clause) or not _CONDITION.search(clause)):
                    return False
                clause_names = self._names(clause)
                claims = [source for source, cue in _MECHANICS if cue.search(clause)]
                if not claims:
                    if len(set(clause_names)) == 1:
                        carried_owner = clause_names[0]
                    elif clause_names:
                        carried_owner = None
                    continue
                slots = list(_SLOT.finditer(clause))
                if not slots and idx == 0 and prev_anchor and not clause_names and _ABILITY_ANAPHORA.search(clause):
                    owner, slot = prev_anchor
                    tail = ""
                else:
                    if len({m[0] for m in slots}) != 1:
                        return False
                    slot = slots[0][0]
                    owners = self._names(clause[:slots[0].start()])
                    if not owners:
                        candidate = self._slot_owner(clause, slots[0]) or carried_owner
                        if candidate:
                            owners = [candidate]
                    if not owners or len(set(owners)) != 1:
                        return False
                    owner = owners[0]
                    tail = clause[slots[0].end():]
                for target in self.name_pattern.finditer(tail):
                    if target[0] == owner:
                        continue
                    prefix, suffix = tail[:target.start()], tail[target.end():]
                    if not (re.search(r"(?:\b(?:against|interrupt|vs|on|from|contra|de|del|contre|du|gegen|von|"
                                      r"przeciwko|\u043f\u0440\u043e\u0442\u0438\u0432|\u043f\u0440\u043e\u0442\u0438|\u0440\u044b\u0432\u043e\u043a|\u0440\u0438\u0432\u043e\u043a|\u0440\u044b\u0432\u043a\u0430|\u0440\u0438\u0432\u043a\u0430|\u043a\u043e\u043c\u0431\u043e)|打断|阻止)\s*$", prefix)
                            or re.match(r"(?:['’]s\s+|의\s*)?(?:eq|qe|dash|combo|돌진|콤보)(?![a-z])", suffix.lstrip())):
                        return False
                kit = self.kit_names.get(owner, {})
                entry = kit.get("passive", {}) if slot == "passive" else kit.get("spells", kit).get(slot.upper(), {})
                source = normalize(entry.get("summary", ""))
                if not all(pattern.search(source) for pattern in claims):
                    return False
                negative = re.search(r"\b(?:cannot|not)\b", source)
                denial = re.search(r"\b(?:cannot|not|\u043d\u0435|no puede|ne peut|nicht|nie|n\u00e3o)\b|n['\u2019]t\b|\ubabb|\uc54a|\u306a\u3044|\u4e0d\u53ef|\u4e0d\u80fd|\u65e0\u6cd5|maz|mez",
                                   clause)
                if bool(negative) != bool(denial) or _ABSOLUTE.search(clause):
                    return False
                if re.search(r"\b(?:if|unless|only|cannot|not)\b", source):
                    if not _CONDITION.search(clause):
                        return False
                    if ("wall" in source and re.search(r"\b(?:if|when|\u0435\u0441\u043b\u0438|\u044f\u043a\u0449\u043e|si|wenn|je\u015bli|se|e\u011fer)\b|\uba74|\u5834\u5408|\u5982\u679c", clause)
                            and not re.search(r"wall|terrain|\u0441\u0442\u0435\u043d|\u0441\u0442\u0456\u043d|\ubcbd|\u58c1|\u5899|muro|pared|mur|wand|mauer|\u015bcian|duvar", clause)):
                        return False
                carried_owner = owner if len(set(clause_names)) <= 1 else None
            prev_anchor = self._sentence_kit_anchor(sentence)
        return True

    def _samples(self, text):
        cleaned = _TIER.sub(" ", text)
        return {int(m[1]) for m in _COUNT.finditer(cleaned)
                if m.lastgroup == "games" and not self._cohort_count(cleaned, m)}

    def _metric_label(self, text):
        """A continuation can carry a sample, but never a new unrecognized subject."""
        label = self._strip_horizon(text)
        label = _COUNT.sub(" ", _PERCENT.sub(" ", label))
        for cue in (WIN_RATE, _PRESENCE, _BAN_RATE):
            label = cue.sub(" ", label)
        return not _QUALIFIER.sub("", label)

    def _cohort_count(self, clause, match):
        meta = self.facts.get("meta", {})
        if int(match[1]) != meta.get("matches", meta.get("total_matches")):
            return False
        if match.lastgroup != "matches" and not _SHARED_GAMES.fullmatch(match[match.lastgroup]):
            return False
        prefix = self._strip_horizon(clause[:match.start()])
        # Allow a parenthetical cohort total after a role intro.
        open_paren = prefix.rfind("(")
        if open_paren != -1 and ")" not in prefix[open_paren:]:
            inner = prefix[open_paren + 1:]
            if not self._names(inner) and not requested_roles(inner) and not _HEADER.sub("", _LEAGUE.sub("", _TIER.sub(" ", inner))):
                return True
        if self._names(prefix) or requested_roles(prefix):
            return False
        return not _HEADER.sub("", _LEAGUE.sub("", _TIER.sub(" ", prefix)))

    def _mask_kit(self, clause):
        """Each field belongs to the nearest explicit owner and local slot."""
        if not self.kit_names or not self.name_pattern:
            return clause
        owner = slot = None
        offset = 0

        def field(m):
            nonlocal owner, slot, offset
            key = next(key for key in _FIELDS if m[key])
            gap = clause[offset:m.start()]
            names = list(self.name_pattern.finditer(gap))
            if names:
                owner = names[-1][0]
                slot = None
                before = gap[:names[-1].start()]
                if marker := re.search(r"(?<![a-z0-9_])([qwer])\s+(?:(?:of|de|von|\u0443)\s+)?$", before):
                    if len(names) == 1:
                        slot = marker[1].upper()
                gap = gap[names[-1].end():]
            kit = self.kit_names.get(owner)
            if not kit:
                return m[0]
            slots = list(_SLOT.finditer(gap))
            # Portuguese "e alcance" continues the preceding slot.
            if slots and not (slots[-1][0] == "e" and m["range"] == "alcance" and slot and not names):
                marker = slots[-1]
                # A slot after a contrast cannot silently reuse the prior champion.
                if not names and _KIT_JOIN.sub("", gap[:marker.start()]):
                    return m[0]
                slot = marker[0].upper()
                gap = gap[marker.end():]
            if slot:
                spell = kit.get("spells", kit).get(slot, {})
                if key not in ("cooldown", "range"):
                    return m[0]
                if name := spell.get("name"):
                    gap = gap.replace(normalize(name), "", 1)
                value = spell.get(key)
            else:
                # A bare localized range can describe the base attack only.
                value = kit.get("attackrange" if key == "range" and m["range"] == "\uc0ac\uac70\ub9ac" else key)
            if value is None or _KIT_JOIN.sub("", gap) or (m["seconds"] and key != "cooldown"):
                return m[0]
            if rank_token := m["rank"] or m["ordinal"]:
                ranks = str(value).split("/")
                rank = int(rank_token)
                if not slot or rank > len(ranks):
                    return m[0]
                value = ranks[rank - 1]
            actual = m["number"].replace(",", ".")
            if slot:
                if actual != str(value) and (key != "cooldown" or rank_token or actual != str(value).split("/")[0]):
                    return m[0]
            elif "/" in actual or Decimal(actual) != Decimal(str(value)):
                return m[0]
            offset = m.end()
            return "kit field"

        clause = re.sub(r"\b(\d+(?:\.\d+)?)[ -]seconds? cooldown\b", r"cooldown \1s", clause)
        return _KIT_FIELD.sub(field, clause)

    def _mask_scouting(self, clause):
        """Bind a whole local observation before the generic role and stage counters."""
        if not self.scouting_maps or not self._scope_matches(clause, allow_workspace=False):
            return clause
        names = self._names(clause)
        if len(names) == 1 and names[0] in self.scouting_teams and not requested_roles(_COUNT.sub("", clause)):
            total = next((v for group, v in self.scouting_maps.items() if names[0] in group), None)
            return _COUNT.sub(lambda m: "sample" if int(m[1]) == total and (
                m.lastgroup == "maps_analyzed" or _SHARED_GAMES.fullmatch(m[m.lastgroup])
            ) else m[0], clause)
        teams = [name for name in names if name in self.scouting_teams]
        champions = [name for name in names if name not in self.scouting_teams]
        if len(champions) != 1 or len(teams) > 1 or requested_roles(_COUNT.sub("", clause)):
            return clause
        if (not teams and len(self.scouting_maps) == 1 and self.name_pattern and _FRACTION.search(clause)
                and _PICKED.search(clause) and re.match(r"^name is their\b", self.name_pattern.sub("name", clause).strip())):
            sole_team = next(iter(self.scouting_maps))
            teams = [next(iter(sole_team))]
        if not teams:
            # A compact scouting row may inherit the sole displayed subject, never a comparison.
            if len(self.scouting_maps) != 1 or not self.name_pattern:
                return clause
            row = self.name_pattern.sub("name", clause).strip()
            if not re.fullmatch(r"name\s*[·:—-]\s*\d+ bans?", row):
                return clause
            team = next(iter(self.scouting_maps))
        else:
            team = next(group for group in self.scouting_maps if teams[0] in group)
        if teams and _PICKED.search(clause) and names[0] in team and not _BAN_BY.search(clause):
            for owner, subject, row in self.game_picks:
                if owner != team or champions[0] not in subject or row["game"] != self.facts.get("workspace", {}).get("map"):
                    continue
                # The denominator here belongs to this game number, not the whole profile.
                clause = re.sub(rf"\b{row['picks']} (?:times|veces|\u0440\u0430\u0437) (?:in|en|\u0432) {row['maps']} map "
                                r"(?:drafts|\u0434\u0440\u0430\u0444\u0442\u0430\u0445|selecciones)\b", "sample", clause)
        if _FRACTION.search(clause) and teams and _PICKED.search(clause):
            if "future map" in clause or "prior map" in clause:
                return clause
            matches = list(_FRACTION.finditer(clause))
            if len(matches) > 2:
                return clause
            for owner, subject, row in self.game_picks:
                if team != owner or champions[0] not in subject or row["game"] != self.facts.get("workspace", {}).get("map"):
                    continue
                if re.search(r"\b(?:bans?|banned|wins?|won|losses|\u043f\u043e\u0431\u0435\u0434\w*|\u0431\u0430\u043d\w*|victorias?)\b|승리|밴", clause):
                    return clause
                if "most frequent" in clause and any(
                        other["picks"] > row["picks"] for club, _, other in self.game_picks
                        if club == owner and other["game"] == row["game"]):
                    return clause
                for i, match in enumerate(matches):
                    start = matches[i - 1].end() if i else 0
                    end = matches[i + 1].start() if i + 1 < len(matches) else len(clause)
                    # Attach a qualifier to its nearest fraction, including parenthetical continuations.
                    before, after = clause[start:match.start()], clause[match.end():end]
                    if i:
                        before = re.split(r"[,·(]", before)[-1]
                    if i + 1 < len(matches):
                        after = re.split(r"[,·(]", after)[0]
                    access = _OPEN_ACCESS.search(before + " " + after)
                    expected = ((row.get("picked_when_open"), row.get("open_maps")) if access
                                else (row["picks"], row["maps"]))
                    if not expected[1] or tuple(map(int, match.groups())) != expected:
                        return clause
                return _FRACTION.sub("sample", clause)
        against, by = _BAN_AGAINST.search(clause), _BAN_BY.search(clause)
        if against and by:
            if by[0] != "banned" or clause[by.end():against.start()].strip() or by.start() >= against.start():
                return clause
            by = None
        if by and names[0] not in team and not re.search(r"\b(?:by|por)\b", clause):
            return clause
        direction = "against" if against else "by"
        if teams and (cue := against or by) and cue[0] in ("by", "against", "vs", "versus", "contra", "por", "\u043f\u0440\u043e\u0442\u0438\u0432", "\u043e\u0442"):
            following = self._names(clause[cue.end():])
            if not following or following[0] not in team:
                return clause
        for owner, subject, key, count in self.scouting_bans:
            if team == owner and champions[0] in subject and key == direction:
                original = clause
                if (by or against) and re.search(r"\b(?:banned|bans?|banear|baneó|baneos?|\u0437\u0430\u0431\u0430\u043d\u0438\u043b\w*|\u0431\u0430\u043d\w*)\b|밴", clause):
                    clause = _BAN_TIMES.sub(lambda m: "count" if int(m[1]) == count else m[0], clause)
                clause = _COUNT.sub(lambda m: "count" if m.lastgroup == "bans" and int(m[1]) == count else m[0], clause)
                if teams and clause != original:
                    total = self.scouting_maps[team]
                    clause = _COUNT.sub(lambda m: "sample" if int(m[1]) == total and (
                        m.lastgroup == "maps_analyzed" or _SHARED_GAMES.fullmatch(m[m.lastgroup])
                    ) else m[0], clause)
                return clause
        return clause

    def _mask_series(self, text):
        workspace = self.facts.get("workspace", {})
        step = self.facts.get("next_draft_action", {})
        current = workspace.get("map", workspace.get("game_no"))
        series = workspace.get("series_format")
        if not series and workspace.get("max_games") in (3, 5):
            series = f"BO{workspace['max_games']}"
        if series in ("BO3", "BO5"):
            text = re.sub(rf"\b(?:best of|al mejor de|\u0434\u043e) {series[-1]}\b(?![.,]\d)|\b{series[-1]}전제", "format", text)
        if branch := self.facts.get("forge_simulation"):
            count = len(branch["ally_slots"])
            text = re.sub(rf"\bbranch {re.escape(str(branch['branch']).lower())} (?:has |with )?{count}/5 picks?\b",
                          "branch picks", text)

        def game(m):
            number = int(next(g for g in m.groups() if g))
            if current == number:
                return "map"
            prefix, suffix = text[:m.start()], text[m.end():]
            if current and number > current and series in ("BO3", "BO5") and number <= int(series[-1]):
                if _FUTURE.search(prefix) or suffix.startswith(" if reached"):
                    return "future map"
                if self.facts.get("reserve", {}).get("target") == number and prefix.endswith("before checking "):
                    return "future map"
            if current and number < current:
                prior = workspace.get("fearless", {})
                picks = prior.get(number) or prior.get(str(number)) or {}
                # A prior-map exclusion must name the champion from that exact map.
                context = re.split(r"[.!?;,\n]", prefix)[-1]
                if re.search(r"\b(?:spent|unavailable|excluded|picked|used) (?:from|in|on) $", context):
                    ids = {cid for _, _, cid in champion_spans(context, workspace.get("champions", {}))}
                    if ids and ids <= {cid for team in picks.values() for cid in team}:
                        return "prior map"
            if current and number < current and (number in workspace.get("fearless", {}) or
                    re.search(r"\b(?:confirmed on|\u0437\u0430\u0444\u0438\u043a\u0441\u0438\u0440\u043e\u0432\u0430\u043d\u044b \u043d\u0430) $", prefix)):
                if re.search(r"\b(?:prior|previous|confirmed on|\u0437\u0430\u0444\u0438\u043a\u0441\u0438\u0440\u043e\u0432\u0430\u043d\u044b \u043d\u0430|\u043f\u0440\u043e\u0448\u043b\u0430\u044f|anterior|이전) $", prefix):
                    return "prior map"
            return m[0]

        # Series overview ranges and instructions to review another format are not current-map claims.
        text = re.sub(r"\b(?:map 1|g1)[-–](?:g)?5\b", "series range", text)
        if current and re.search(r"\bg[1345]\b", text):
            text = re.sub(r"\bg([1345])\b", r"game \1", text)
        text = _MAP.sub(game, text)
        if _MAP.search(text):
            return None
        if not series:
            text = re.sub(r"\breview bo[35]\b", "review format", text)
        if any(m[0] != (series or "").lower() for m in re.finditer(r"\bbo\d+\b", text)):
            return None
        text = re.sub(r"\bbo[35]\b", "format", text)
        if (turn := step.get("turn_number")) is not None:
            text = re.sub(rf"\b(?:turn|\u0445\u043e\u0434|turno)\s*{turn}\b(?![:.]\d)|\b{turn}턴", "turn", text)
        if (opened := step.get("open_pool_count")) is not None:
            text = re.sub(rf"(?<![\w.,+-]){opened}\s+(?:open|available|\u0434\u043e\u0441\u0442\u0443\u043f\u043d\w*|disponibles?)\b|"
                          rf"\b{opened}명\s*(?:가능|오픈)", "pool", text)
            text = re.sub(
                rf"\b(?:open pool|available champions|champions available|\u0434\u043e\u0441\u0442\u0443\u043f\u043d\u043e|\u043e\u0442\u043a\u0440\u044b\u0442\u043e|disponibles)\s*:?\s*"
                rf"{opened}(?!\d|[.,]\d)(?: \u0447\u0435\u043c\u043f\u0438\u043e\u043d\w*)?|(?<![\w.,+-]){opened} (?:champions? (?:open|available)|"
                rf"campeones disponibles|\u0447\u0435\u043c\u043f\u0438\u043e\u043d\w* \u0434\u043e\u0441\u0442\u0443\u043f\u043d\w*)\b|\b{opened}명\s*선택\s*가능", "pool", text)
        if (n := workspace.get("excluded_count", workspace.get("prior_exclusions_count"))) is not None:
            text = re.sub(rf"(?<![\w.,+-]){n} champions? (?:are |is )?(?:already )?spent\b", "exclusions", text)
            text = re.sub(rf"\b(?:\u0438\u0441\u043a\u043b\u044e\u0447\u0435\u043d\u043e|\u043d\u0435\u0434\u043e\u0441\u0442\u0443\u043f\u043d\u043e) {n} \u0447\u0435\u043c\u043f\u0438\u043e\u043d\w*\b|\b{n} (?:spent champions|prior picks|"
                          rf"campeones excluidos)\b|\b{n}명 제외", "exclusions", text)
            text = re.sub(
                r"(?:fearless|피어리스|フィアレス|无畏)\s*(?:excludes|\u0438\u0441\u043a\u043b\u044e\u0447\u0430\u0435\u0442|\u0438\u0441\u043a\u043b\u044e\u0447\u0435\u043d\u043e|\u0432\u0438\u043a\u043b\u044e\u0447\u0430\u0454|\u0432\u0438\u043a\u043b\u044e\u0447\u0435\u043d\u043e|"
                r"excluye|exclut|schließt aus|wyklucza|exclui|hariç|제외|除外|排除|loại|يستبعد)\s*:?\s*"
                rf"{n}(?!\d|\.\d)|(?<![\w.,+-]){n}\s+(?:fearless exclusions?|\u0447\u0435\u043c\u043f\u0438\u043e\u043d\w* \u0438\u0441\u043a\u043b\u044e\u0447\u0435\u043d\w*)\b|"
                rf"\bse excluyeron {n} campeones\b", "exclusions", text)
        return text

    def _mask_numbers(self, clause):
        # Consume only the matched span. A second use of the same digits needs its own evidence.
        clause = self._mask_scouting(clause)
        names = self._subjects(clause)
        roles = requested_roles(_COUNT.sub("sample", clause))
        meta = self.facts.get("meta", {})
        if names is not None:
            for cid, games in meta.get("sample_games", {}).items():
                name = self.facts.get("catalog", {}).get(cid, cid)
                sample = f"Stage sample · {name} appeared in {games} of {meta['matches']} games"
                if clause.strip() == sample.casefold():
                    return "stage sample"

            if _COUNT.search(clause) and not self._scope_matches(clause, allow_workspace=False):
                return clause

            def count(m):
                if self._cohort_count(clause, m):
                    return "sample"
                prefix = clause[:m.start()]
                if not self._names(prefix) or any(f.start("number") == m.start() for f in _KIT_FIELD.finditer(clause)):
                    return m[0]
                pieces = re.split(_CONJUNCTION + r"|[,\u3001](?!\d)", prefix)
                if len(pieces) > 1 and not self._names(pieces[-1]) and not self._metric_label(pieces[-1]):
                    return m[0]
                if any(k == m.lastgroup and v == int(m[1]) and self._matches(e, r, names, roles)
                       and (len(e) == 1 or names[0] in self.scouting_teams or _OPPONENT.search(clause))
                       for e, r, k, v in self.counts):
                    return "count"
                return m[0]

            clause = _COUNT.sub(count, clause)
            if _COUNT.search(clause):
                # A conflicting unit must not subsequently be consumed as a stat or patch.
                return clause
            for entities, role, key, value in self.counts:
                if key == "lane_delta_15m_avg" and self._matches(entities, role, names, roles):
                    clause = re.sub(r"\blane(?:_| )delta(?:_| )15m(?:_| )avg[: ]+" +
                                    re.escape(str(value)) + r"(?!\w|\.\d)", "lane delta", clause)
        clause = self._mask_kit(clause)
        clause = self._strip_horizon(clause)
        patches = (self.meta_selected_patch, self.workspace_patch)
        if self.workspace_patch and self.facts.get("requested_intent") == "draft_plan":
            patches = (self.workspace_patch,)
        for patch in patches:
            if patch:
                clause = _PATCH.sub(lambda m: "patch" if (m[1] or m[2]) == patch else m[0], clause)
                clause = re.sub(r"(?:\bon +|\()" + re.escape(patch.casefold()) + r"(?!\w|\.\d)", "patch", clause)
        return clause

    def check_patch_changes(self, text):
        """Validate complete change clauses before masking any of their numbers."""
        diff = self.facts.get("cached_diff", {})
        if unsupported_performance(text):
            return None
        if not diff and not self.facts.get("forge_simulation"):
            return text
        changed = {row["champion_id"]: _patch_fields(row) for row in diff.get("changes", [])}
        unchanged = set(diff.get("unchanged_champions", []))
        aliases = {word: cid for cid, name in self.facts.get("catalog", {}).items()
                   for word in alias_forms(cid, name)}
        versions = (diff.get("from"), diff.get("to"))
        # Preserve table rows, punctuation and scope boundaries for the other verifiers.
        parts = re.split(f"({_KIT_SENTENCE.pattern})", normalize(text))
        for index in range(0, len(parts), 2):
            sentence = parts[index]
            # A replay can lose vision and a lane can lose priority without any balance change.
            claim = _PATCH_CLAIM.search(sentence)
            direction_cue = _PATCH_DIRECTION.search(sentence)
            if not (claim or direction_cue or re.search(
                    r"\b(?:patch.{0,40}(?:more|less|extra|stronger|weaker)|"
                    r"(?:got|received|improved|weakened|strengthened|more|less|extra).{0,40}patch)\b", sentence)):
                continue
            if (not claim or claim[0] in ("change", "changes", "changed")) and not (
                    self._names(sentence) or "patch" in sentence or self.facts.get("forge_simulation")):
                continue
            if diff.get("status", "ready") != "ready" or not all(versions):
                return None
            owner = direction = None
            for clause in _PATCH_SEPARATOR.split(sentence):
                body = clause.strip()
                if not body:
                    continue
                if self.name_pattern and (match := self.name_pattern.match(body)):
                    owner = aliases.get(match[0])
                    direction = None
                    body = body[match.end():].removeprefix("'s").removeprefix("’s").strip(" ·:")
                elif not direction:
                    return None
                body = body.replace("no cached " + " to ".join(versions) + " ", "no cached ")
                body = body.removesuffix(" in " + versions[1]).removesuffix(" this patch").strip()
                body = re.sub(r"^(?:was|is|has|had|remains) ", "", body)
                if owner in unchanged and _UNCHANGED.fullmatch(body):
                    continue
                if owner not in changed:
                    return None
                if body == "changed":
                    continue
                direction = _patch_delta(body, changed[owner], direction)
                if not direction:
                    return None
            parts[index] = "cached comparison"
        return "".join(parts)

    def checked_numbers(self, text, question):
        """Only exact typed observations and conventional labels bypass the shared numeric gate."""
        text = normalize(text)
        workspace = self.facts.get("workspace", {})
        meta = self.facts.get("meta", {})
        diff = self.facts.get("cached_diff", {})
        labels = []
        if text == normalize(self.facts.get("legal_name", "")):
            return "legal champion"
        for book in self.facts.get("playbook_blueprints", []):
            labels.append(f"· {book['patch_id']} · {book['status']}")
        for row in self.facts.get("clash", {}).get("roles", []):
            labels.append(f"{row['role']} · {row['status']} · {row['ready_count']} ready")
        for window in self.facts.get("tactical_reference", {}).get("windows", []):
            if window["event"] in objective_events(text):
                labels.append(_CLOCK.sub("clock", window["timing"]))
        question = normalize(question)
        build = self.facts.get("reference_only", {}).get("build")
        if build:
            version = re.escape(normalize(build))
            source = (r"(?:data\s*dragon(?:\s+(?:build|version))?|build|edition|\u0432\u0435\u0440\u0441\u0438\w*|\u0438\u0437\u0434\u0430\u043d\u0438\w*|"
                      r"\u0432\u0435\u0440\u0441\u0456\w*|\u0432\u0438\u0434\u0430\u043d\w*|versi\u00f3n|version|vers\u00e3o|s\u00fcr\u00fcm|\ube4c\ub4dc|\u30d3\u30eb\u30c9|\u7248\u672c)")
            citation = rf"(?:{source}\s*v?{version}(?!\d|\.\d)|(?<![\d.]){version}\s*(?:\uae30\uc900|\u7248\u672c|\u7248))"
            text = re.sub(citation, lambda m: m[0] if _COUNT.match("1" + text[m.end():]) else "catalog edition", text)
        text = self._mask_series(text)
        if text is None:
            return None
        if len(scores := workspace.get("scores", {})) == 2:
            staff = workspace.get("staff_team")
            a, b = (scores[staff], next(v for k, v in scores.items() if k != staff)) if staff in scores else scores.values()
            text = re.sub(
                r"(?:score|\u0441\u0447[\u0435\u0451]\u0442|\u0440\u0430\u0445\u0443\u043d\u043e\u043a|marcador|r\u00e9sultat|spielstand|wynik|placar|skor|\uc2a4\ucf54\uc5b4|\u30b9\u30b3\u30a2|\u6bd4\u5206|"
                r"t\u1ef7 s\u1ed1|\u0627\u0644\u0646\u062a\u064a\u062c\u0629)\s*(?:is\s+|:\s*)?" + str(a) + r"\s*(?:to|[-\u2013\u2014:]|\u043a|\u0434\u043e|\ub300|\u5bfe|\u6bd4)\s*" + str(b)
                + r"(?!\d|\.\d)", "score", text)
        if brief := workspace.get("active_brief"):
            text = re.sub(
                r"(?:brief version|\u0432\u0435\u0440\u0441\u0438\u044f \u0431\u0440\u0438\u0444\u0430|\u0432\u0435\u0440\u0441\u0456\u044f \u0431\u0440\u0438\u0444\u0443|versi\u00f3n del informe|version du brief|briefing-version|"
                r"wersja briefu|vers\u00e3o do briefing|brifing s\u00fcr\u00fcm\u00fc|\ube0c\ub9ac\ud551 \ubc84\uc804|\u30d6\u30ea\u30fc\u30d5\u7248|\u7b80\u62a5\u7248\u672c|phi\u00ean b\u1ea3n t\u00f3m t\u1eaft|"
                r"\u0625\u0635\u062f\u0627\u0631 \u0627\u0644\u0645\u0648\u062c\u0632)\s*:?\s*" + str(brief["version"]) + r"(?!\d|\.\d)", "brief", text)
        if meta.get("requested_patch"):
            labels.append(f"Patch {meta['requested_patch']} · {meta['patch_matches']} matches")
        reserve = self.facts.get("reserve", {})
        for scenario in (reserve, *reserve.get("scenarios", {}).values()):
            if "count" in scenario and "listed" in scenario:
                labels.append(f"{scenario['count']}/{scenario['listed']} listed options")
        if self.facts.get("requested_intent") == "tactical_brief" or _FIVE_MIN.search(question):
            text = _FIVE_MIN.sub("brief length", text)
        levels = {m[1] or m[2] for m in _LEVEL.finditer(question)}
        text = _LEVEL.sub(lambda m: "level" if (m[1] or m[2]) in levels else m[0], text)
        if (meta or self.facts.get("meta_by_role") or self.facts.get("matchup_context")
                or self.facts.get("matchup_query") or _TIER.search(question)):
            text = _TIER.sub(" label ", text)
        if diff.get("from") and diff.get("to"):
            labels.append(f"Cached builds {diff['from']} to {diff['to']}")
            for champion in diff["changes"]:
                for change in champion["changes"]:
                    field = change["field"]
                    readable = field.replace("_burn", "").replace("_", " ").replace(".", " ")
                    values = f"{change['before']} to {change['after']}"
                    labels.append(f"Cached {diff['from']} to {diff['to']} · {champion['name']} {readable} {values}")
        for label in labels:
            if not any(c.isdigit() for c in label):
                continue
            text = re.sub(r"(?<!\w)" + re.escape(label) + r"(?!\w|\.\d)", "label", text, flags=re.I)
        # A different sentence cannot supply a name or slot.
        text = re.sub(r"(?:[^.!?;\u3002\n]|\.(?=\w))+", lambda m: self._mask_numbers(m[0]) if re.search(
            r"\d", m[0]) else m[0], text)
        # Never mask a failed count as part of a digit-bearing alias.
        if _COUNT.search(text) or _KIT_FIELD.search(text) or _LEVEL.search(text) or _TIER.search(text):
            return None
        if self.name_pattern:
            text = self.name_pattern.sub(lambda m: re.sub(r"\d+", "id", m[0]), text)
        return None if DIGIT_ALIAS.search(text) else text

    def bound(self, text):
        """Fail closed on mixed metrics, ambiguous sides or conflicting local labels."""
        # Keep comma-separated times and a leading event label together.
        text = re.sub(r",\s*(?=(?:(?:at|previously)\s+)?\d{1,2}:\d{2})", " ", text, flags=re.I)
        text = normalize(text).replace("\u066a", "%")
        pending = set()
        for clause in _CLAUSE.split(text):
            if not clause.strip():
                continue
            events = set(objective_events(clause))
            clocks = _CLOCK.findall(clause)
            if clocks:
                if not events and not re.search(r"\b(?:map note|staff note|replay cursor)\b", clause):
                    events = pending
                if not events and not set(clocks).issubset(self.workspace_clocks):
                    return False
                if any((event, token) not in self.clocks for token in clocks for event in events):
                    return False
            pending = events if not clocks else set()
        return "%" not in text or self._rates_bound(text)

    def _metrics(self, text):
        cues = (("win_rate", WIN_RATE), ("presence", _PRESENCE), ("ban_rate", _BAN_RATE))
        metrics = {kind for kind, cue in cues if cue.search(text)}
        metrics.update(m for m in self.other_metrics if m.replace("_", " ") in text)
        return metrics

    def _names(self, text):
        return [m[0] for m in self.name_pattern.finditer(normalize(text))] if self.name_pattern else []

    def safe_brief_join(self, text, delivered, roles):
        text = normalize(text)
        if (_FORECAST.search(text) or _EXECUTED.search(text) or unsupported_performance(text)
                or unsupported_completion(text, has_custom_brief=delivered)
                or re.search(r"[<>\[\]]|(?:javascript|https?|data):|"
                             r"\b(?:(?:we|they) (?:won|lost) the next (?:map|game)|"
                             r"(?:take|contest|force|use) (?:the |this )?expired window|"
                             r"(?:r|ultimate|ult|cooldown) (?:is |has )?(?:ready now|back up|just reset)|"
                             r"(?:is|are) (?:already |currently )?(?:in|inside|near|at) (?:the )?(?:brush|bush|pit|river)|"
                             r"ataca m[aá]s r[aá]pido|\u0430\u0442\u0430\u043a\u0443\u0435\u0442 "
                             r"\u0431\u044b\u0441\u0442\u0440\u0435\u0435)\b", text)):
            return False
        if roles:
            scope = re.sub(r"\b(?:mid[- ]?game|supporting|supported|unsupported)\b", "", text)
            if set(_ordered_matches(scope, _ROLE_HINTS)) - set(roles):
                return False
        simulation = self.facts.get("forge_simulation")
        if simulation:
            if any(branch.upper() != simulation["branch"] for branch in re.findall(r"\bbranch ([ab])\b", text)):
                return False
            for slot in simulation["ally_slots"]:
                if roles and slot["role"] not in roles and set(self._names(text)) & alias_forms(
                        slot["champion_id"], slot["champion_name"]):
                    return False
        return True

    def brief_context_matches(self, headings, text):
        """A true standalone observation can be false under another row or column."""
        body = normalize(text)
        subjects = set(self._names(body))
        slots = set(_SLOT.findall(body))
        phases = set(_ordered_matches(body, _PHASES))
        metrics = self._metrics(body)
        fields = {key for match in _KIT_FIELD.finditer(body) for key in _FIELDS if match[key]}
        for label in headings:
            label = normalize(label)
            names = set(self._names(label))
            if names and subjects and not subjects <= names:
                return False
            if slots and (expected := set(_SLOT.findall(label))) and not slots <= expected:
                return False
            if phases and (expected := set(_ordered_matches(label, _PHASES))) and not phases <= expected:
                return False
            expected_metrics = self._metrics(label)
            expected_fields = {k for k, cue in _FIELDS.items() if re.search(rf"\b(?:{cue})\b", label)}
            if ((fields or metrics) and (expected_fields or expected_metrics)
                    and not (fields <= expected_fields and metrics <= expected_metrics)):
                return False
        return True

    def _claim(self, clause, names, roles, games=None):
        tokens = _PERCENT.findall(clause)
        metrics = self._metrics(clause)
        if len(tokens) != 1 or len(metrics) != 1:
            return False
        value = _decimal(tokens[0])
        whole = bool(names and re.fullmatch(r"\d+\s*%", tokens[0]))
        matches = [row for row in self.rates if row.metric in metrics
                   and (row.value == value or whole and round(row.value) == value)
                   and (games is None or row.games == games)]
        if names:
            return any(self._matches(row.entities, row.role, names, roles) for row in matches)
        if roles:
            return False
        # Preserve standalone historical labels only for a single possible subject.
        label = WIN_RATE.sub("", _PRESENCE.sub("", _PERCENT.sub("", clause)))
        if re.sub(r"\b(?:historical|stage|smoothed|\u0438\u0441\u0442\u043e\u0440\u0438\u0447\u0435\u0441\u043a\w*|\u0456\u0441\u0442\u043e\u0440\u0438\u0447\u043d\w*|\u043f\u0440\u043e-\u0441\u0446\u0435\u043d\u044b|\u043d\u0435 \u043f\u0440\u043e\u0433\u043d\u043e\u0437 \u043f\u043e\u0431\u0435\u0434\u044b|históric\w*|"
                  r"historique|historische|historyczne|과거)\b|過去の|历史|[\W_]", "", label):
            return False
        subjects = {r.entities for r in self.rates if r.metric in metrics}
        return len(subjects) == len(matches) == 1 and len(matches[0].entities) == 1

    def _table_row(self, headers, cells):
        if len(headers) != len(cells):
            return False
        subjects = [i for i, h in enumerate(headers) if re.search(
            r"champion|team|subject|name|\u0447\u0435\u043c\u043f|\u043a\u043e\u043c\u0430\u043d\u0434|\u0456\u043c\u2019\u044f|\u0433\u0435\u0440\u043e\u0439|\ucc54\ud53c\uc5b8|\ud300|\u30c1\u30e3\u30f3\u30d4\u30aa\u30f3|\u82f1\u96c4|\u961f\u4f0d|campe\xf3n|equipo|\xe9quipe|held", h)]
        if len(subjects) != 1:
            return False
        names = self._names(cells[subjects[0]])
        roles = set(requested_roles(" ".join(headers + cells)))
        if len(names) != 1 or self._names(" ".join(cells)) != names or self._names(" ".join(headers)):
            return False
        for header, cell in zip(headers, cells):
            if re.search(r"\b(?:role|lane|posici\xf3n|r\xf4le|rolle|\u0440\u043e\u043b\u044c)\b|\ud3ec\uc9c0\uc158|\u30ed\u30fc\u30eb|\u4f4d\u7f6e", header) and len(requested_roles(cell)) != 1:
                return False
            if "%" in cell and (len(self._metrics(header)) != 1 or not self._claim(header + " " + cell, names, roles)):
                return False
        return True

    def _bare_qualifier(self, text):
        stripped = _OPPONENT.sub("", _PATCH.sub("", self._strip_horizon(text)))
        if self.name_pattern:
            stripped = self.name_pattern.sub("", stripped)
        return not re.sub(r"\b(?:on|in|for|only|\u043d\u0430|\u0432|\u0442\u043e\u043b\u044c\u043a\u043e)\b|[\W_]", "", stripped)

    def _rates_bound(self, text):
        lines = text.splitlines()
        heading = ""
        scope_heading = ""
        headers = None
        for index, line in enumerate(lines):
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if headers and len(cells) > 1:
                if "%" in line and (scope_heading and (_OPPONENT.search(scope_heading)
                                                       or not self._patches_match(scope_heading))
                                    or not self._table_row(headers, cells)):
                    return False
                continue
            headers = None
            if len(cells) > 1 and index + 1 < len(lines) and re.fullmatch(r"[\s|:-]*---[\s|:-]*", lines[index + 1]):
                if "%" in line:
                    return False
                headers, heading = [_METRIC_ALIASES.get(h, h) for h in cells], ""
                continue
            bullet = re.match(r"^\s*(?:[-*+] |#+ |\d+\. )", line)
            if not line.strip():
                heading, scope_heading = "", ""
                continue
            if bullet or self._names(line):
                heading = ""
            if "%" not in line:
                if bullet and len(self._names(line)) == 1:
                    heading = line
                elif line.rstrip().endswith(":") and (_OPPONENT.search(line) or not self._patches_match(line)):
                    scope_heading = line
                elif not line.startswith(" "):
                    scope_heading = ""
                continue
            # A conjunction may introduce another metric for the same subject.
            line = re.sub(r"\b(smoothed_stage_wr_pct|presence_pct|ban_rate_pct)\b(?=\s*[:=]?\s*\d)",
                          lambda m: _METRIC_ALIASES[m[1]], line)
            # A conjunction between two members of one named duo is part of its subject.
            if _OPPONENT.search(line) and self.name_pattern:
                line = re.sub(_CONJUNCTION,
                              lambda m: " + " if self.name_pattern.match(line, m.end())
                              and any(n.end() == m.start() for n in self.name_pattern.finditer(line, 0, m.start()))
                              else m[0], line)
            parts = _SENTENCE.split(line)
            separators = _SENTENCE.findall(line)
            for i, segment in enumerate(parts):
                if "%" not in segment:
                    if i and "%" in parts[i - 1] and (_OPPONENT.search(segment) or not self._patches_match(segment)):
                        if self._bare_qualifier(segment):
                            return False
                    continue
                context = " ".join(p for p in (scope_heading, heading if i == 0 else "", segment) if p)
                if not self._patches_match(context):
                    return False
                names = self._subjects(context)
                if names is None or len(names) > 1 and not _OPPONENT.search(context):
                    return False
                samples = self._samples(context)
                roles = set(requested_roles(_COUNT.sub("sample", context)))
                if not names and i and separators[i - 1].strip().isalpha():
                    previous = parts[i - 1]
                    if "%" in previous or _COUNT.search(previous):
                        if not self._metric_label(segment) or not self._patches_match(previous):
                            return False
                        names = self._subjects(previous)
                        if names is None or len(names) > 1 and not _OPPONENT.search(previous):
                            return False
                        roles.update(requested_roles(previous))
                        samples.update(self._samples(previous))
                if len(samples) > 1:
                    return False
                games = next(iter(samples), None)
                if len(names) < 2 and _OPPONENT.search(context):
                    return False
                seen_rate = False
                for part in _METRIC_BREAK.split(segment):
                    if "%" not in part:
                        continue
                    if seen_rate and not self._names(part) and not self._metric_label(part):
                        return False
                    if not self._claim(part, names, roles, games):
                        return False
                    seen_rate = True
        return True


# Location predicates and observations are distinct from coaching instructions.
_OBSERVATION = re.compile(
    r"\b(?:near|behind|inside|hiding|spotted|seen|located|at|in|on|by|wards?|coordinates?|coords?|"
    r"\u0443|\u0432|\u0431\u0456\u043b\u044f|\u0432\u043e\u0437\u043b\u0435|\u043e\u043a\u043e\u043b\u043e|\u043d\u0430 (?=\u0431\u0430\u0440\u043e\u043d|\u0434\u0440\u0430\u043a\u043e\u043d|\u0440\u0435\u043a)|\u043f\u0440\u044f\u0447\w*|\u0445\u043e\u0432\u0430\w*|\u0437\u0430\u043c\u0435\u0447\w*|\u0432\u0430\u0440\u0434\w*|\u043a\u043e\u043e\u0440\u0434\u0438\u043d\u0430\u0442\w*|"
    r"está|están|centinela|est|sont|ist|sind|jest|są|dentro|perto|estão)\b|"
    r"에\s*있|숨어|와드|にいる|にいま|隠れ|ワード|在|躲|插眼", re.I)
_WARD = re.compile(r"\b(?:enemy|opponent|their|\u0432\u0440\u0430\u0436\u0435\u0441\u043a\w*|\u0432\u043e\u0440\u043e\u0436\w*)\s+(?:control )?(?:ward|\u0432\u0430\u0440\u0434)|\b(?:coordinates|coords|\u043a\u043e\u043e\u0440\u0434\u0438\u043d\u0430\u0442\w*)\b", re.I)


def grounded_fact_percentages(facts):
    """A coach note, query or a numeric coincidence cannot authorize a rate."""
    values = set()

    def collect(obj):
        if isinstance(obj, list):
            for item in obj:
                collect(item)
        elif isinstance(obj, dict):
            for key, item in obj.items():
                if key.endswith("_pct") and isinstance(item, str) and _PERCENT.fullmatch(item):
                    values.add(item)
                elif isinstance(item, (dict, list)):
                    collect(item)

    for field in ("meta_by_role", "matchup_context", "scouting"):
        collect(facts.get(field))
    return values


# Only whole, non-numeric abstentions are neutral. Every adjacent claim still passes
# through the normal rate, forecast, redaction and mechanic checks.
_ABSTENTION = re.compile(
    r"(?:no (?:verified |reliable )?(?:lane |matchup )?(?:advantage|edge) (?:is |can be )?(?:verified|established|supported)"
    r"|i (?:cannot|can't) (?:verify|confirm) (?:a |the )?(?:win rate|win probability)"
    r"|no (?:verified )?(?:win rate|win probability)(?: is available| is recorded)?"
    r"|(?:the )?(?:win rate|win probability) (?:is )?(?:unavailable|not recorded|not verified)"
    r"|(?:\u043d\u0435\u0442 \u0434\u0430\u043d\u043d\u044b\u0445 (?:\u043e|\u043f\u043e)|\u043d\u0435 \u043c\u043e\u0433\u0443 \u043f\u043e\u0434\u0442\u0432\u0435\u0440\u0434\u0438\u0442\u044c) (?:\u0432\u0438\u043d\u0440\u0435\u0439\u0442\w*|\u0432\u0435\u0440\u043e\u044f\u0442\u043d\u043e\u0441\u0442\w* \u043f\u043e\u0431\u0435\u0434\u044b)"
    r"|(?:\u0432\u0438\u043d\u0440\u0435\u0439\u0442|\u0432\u0435\u0440\u043e\u044f\u0442\u043d\u043e\u0441\u0442\u044c \u043f\u043e\u0431\u0435\u0434\u044b) (?:\u043d\u0435 \u043f\u043e\u0434\u0442\u0432\u0435\u0440\u0436\u0434\u0435\u043d[\u0430\u043e]?|\u043d\u0435\u0434\u043e\u0441\u0442\u0443\u043f(?:\u0435\u043d|\u043d\u0430)|\u043d\u0435 \u0437\u0430\u0440\u0435\u0433\u0438\u0441\u0442\u0440\u0438\u0440\u043e\u0432\u0430\u043d[\u0430]?)"
    r")(?: for this (?:pairing|matchup|sample)| in this sample| \u0434\u043b\u044f \u044d\u0442\u043e\u0439 \u043f\u0430\u0440\u044b)?")
_DOMINANCE = re.compile(
    r"\b(?:always (?:controls?|wins?|beats?|dominates?|has (?:the )?(?:advantage|edge|priority))"
    r"|(?:dominates?|wins?|controls?) (?:the |this )?(?:lane|matchup)"
    r"|beats? [\w’' -]{1,45} in (?:the )?lane"
    r"|\u0432\u044b\u0438\u0433\u0440\u044b\u0432\u0430\u0435\u0442 (?:\u043b\u0438\u043d\u0438\u044e|\u043b\u0435\u0439\u043d)|gana (?:la )?l[ií]nea"
    r"|(?:is|are) (?:the )?(?:strongest|best) (?:blind |counter)?pick"
    r"|(?:has|have|holds?) (?:an? |the )?(?:clear |guaranteed )?(?:lane |side )?(?:advantage|edge)"
    r"|(?:\u0432\u0441\u0435\u0433\u0434\u0430|\u0433\u0430\u0440\u0430\u043d\u0442\u0438\u0440\u043e\u0432\u0430\u043d\u043d\u043e) (?:\u043a\u043e\u043d\u0442\u0440\u043e\u043b\u0438\u0440\u0443\u0435\u0442|\u0432\u044b\u0438\u0433\u0440\u044b\u0432\u0430\u0435\u0442|\u043f\u043e\u0431\u0435\u0436\u0434\u0430\u0435\u0442|\u0434\u043e\u043c\u0438\u043d\u0438\u0440\u0443\u0435\u0442))\b")


_NUMBER_WORDS = {}
for _units, _tens in (
    ("one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen",
     "twenty thirty forty fifty sixty seventy eighty ninety"),
    ("\u043e\u0434\u0438\u043d \u0434\u0432\u0430 \u0442\u0440\u0438 \u0447\u0435\u0442\u044b\u0440\u0435 \u043f\u044f\u0442\u044c \u0448\u0435\u0441\u0442\u044c \u0441\u0435\u043c\u044c \u0432\u043e\u0441\u0435\u043c\u044c \u0434\u0435\u0432\u044f\u0442\u044c \u0434\u0435\u0441\u044f\u0442\u044c \u043e\u0434\u0438\u043d\u043d\u0430\u0434\u0446\u0430\u0442\u044c \u0434\u0432\u0435\u043d\u0430\u0434\u0446\u0430\u0442\u044c \u0442\u0440\u0438\u043d\u0430\u0434\u0446\u0430\u0442\u044c \u0447\u0435\u0442\u044b\u0440\u043d\u0430\u0434\u0446\u0430\u0442\u044c \u043f\u044f\u0442\u043d\u0430\u0434\u0446\u0430\u0442\u044c \u0448\u0435\u0441\u0442\u043d\u0430\u0434\u0446\u0430\u0442\u044c \u0441\u0435\u043c\u043d\u0430\u0434\u0446\u0430\u0442\u044c \u0432\u043e\u0441\u0435\u043c\u043d\u0430\u0434\u0446\u0430\u0442\u044c \u0434\u0435\u0432\u044f\u0442\u043d\u0430\u0434\u0446\u0430\u0442\u044c",
     "\u0434\u0432\u0430\u0434\u0446\u0430\u0442\u044c \u0442\u0440\u0438\u0434\u0446\u0430\u0442\u044c \u0441\u043e\u0440\u043e\u043a \u043f\u044f\u0442\u044c\u0434\u0435\u0441\u044f\u0442 \u0448\u0435\u0441\u0442\u044c\u0434\u0435\u0441\u044f\u0442 \u0441\u0435\u043c\u044c\u0434\u0435\u0441\u044f\u0442 \u0432\u043e\u0441\u0435\u043c\u044c\u0434\u0435\u0441\u044f\u0442 \u0434\u0435\u0432\u044f\u043d\u043e\u0441\u0442\u043e"),
    ("uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince dieciséis diecisiete dieciocho diecinueve",
     "veinte treinta cuarenta cincuenta sesenta setenta ochenta noventa"),
):
    _NUMBER_WORDS.update({word: n for n, word in enumerate(_units.split(), 1)})
    _NUMBER_WORDS.update({word: n * 10 for n, word in enumerate(_tens.split(), 2)})
_NUMBER_WORDS.update({"\u043e\u0434\u043d\u0430": 1, "\u0434\u0432\u0435": 2, "un": 1, "una": 1})
_NUMBER_WORDS.update({word: n for n, word in enumerate(
    "veintiuno veintidós veintitrés veinticuatro veinticinco veintiséis veintisiete veintiocho veintinueve".split(), 21)})
_NUMBER = r"(?:" + "|".join(_NUMBER_WORDS) + r")"
_QUANTITY = re.compile(
    rf"\b({_NUMBER})(?:[ -](?:y )?({_NUMBER}))?(?=[ -](?:times?|out of|of|seconds?|minutes?|games?|maps?|"
    r"wins?|picks?|bans?|percent|matches|\u0440\u0430\u0437\w*|\u0438\u0437|\u0441\u0435\u043a\u0443\u043d\u0434\w*|\u043c\u0438\u043d\u0443\u0442\w*|\u0438\u0433\u0440\w*|\u043a\u0430\u0440\u0442\w*|\u043f\u0440\u043e\u0446\u0435\u043d\u0442\w*|veces|de|"
    r"segundos?|minutos?|partidas?|mapas?|por ciento)\b)")


def _numeric_words(match):
    value = _NUMBER_WORDS[match[1]]
    if match[2]:
        unit = _NUMBER_WORDS[match[2]]
        if value < 20 or unit > 9:
            return f"{value} {unit}"
        value += unit
    return str(value)


def checked_prose(text, facts, opponent, question="", *, registry=None):
    """Return checked prose or a bounded family. Never return rejected text."""
    text = normalize(text).replace("\u066a", "%")
    text = re.sub(r"\bvs\.(?=\s)", "vs", text)
    if not any(text == normalize(phase["focus"]) for phase in facts.get("tactical_reference", {}).get("phases", [])):
        text = _QUANTITY.sub(_numeric_words, text)
    text = re.sub(r"(?<![\w.-])(?:1-3-1|4-1)\b(?![.-]\d)", lambda m:
                  m[0] if re.search(r"\b(?:score|series|record|down|up|lead|trail)\b", text[max(0, m.start()-30):m.start()])
                  else "formation", text)
    if re.search(r"\b(?:best pick|optimal pick|guaranteed pick)\b", text):
        return None, "forbidden_or_format"
    if re.search(r"\b(?:null|undefined|nan|none|n/a)\b(?! left)", text):
        return None, "mechanic_support"
    if _FORBIDDEN.search(text) or re.search(r"\d(?:games?|maps?|matches|wins?|bans?|seconds?)\b", text, re.I):
        return None, "forbidden_or_format"
    registry = registry or FactRegistry(facts)
    workspace = facts.get("workspace", {})
    for claim in re.finditer(r"\b([\w'-]+) (?:is unbeatable|never plays?|told us|prefers?)\b", text):
        if not registry.name_pattern or not registry.name_pattern.fullmatch(claim[1]):
            return None, "scope_or_horizon"
    for team, side in workspace.get("sides", {}).items():
        wrong = (r"(?:blue|azul|\u0441\u0438\u043d\u0435\u0439|\u0441\u0438\u043d\u044f\u044f|블루)" if side == "Red" else
                 r"(?:red|roj[oa]|\u043a\u0440\u0430\u0441\u043d\u043e\u0439|\u043a\u0440\u0430\u0441\u043d\u0430\u044f|레드)")
        name = re.escape(normalize(workspace["teams"][team]))
        if re.search(rf"\b{name}(?:은|는)?\s*(?:is (?:on )?|on |plays? |: |· |\(|\u043d\u0430 |en (?:el )?(?:lado )?|es )?(?:the )?{wrong}\b|"
                     rf"\b{wrong}(?: side)?\s*(?:team|:|·|–|-)?\s*{name}\b", text):
            return None, "vision_or_perspective"
    if registry.punctuated_names:
        text = registry.name_pattern.sub(
            lambda m: " " + registry.punctuated_names[m[0]] + " " if m[0] in registry.punctuated_names else m[0], text)
    text = "".join("abstention" if _ABSTENTION.fullmatch(clause.strip()) else clause
                   for clause in re.split(r"([.!?;\n])", text))
    # Historical rates cannot establish lane control or an unconditional side advantage.
    if _DOMINANCE.search(text) or re.search(r"라인전?을?\s*이긴다", text):
        return None, "scope_or_horizon"
    # Narrow disclaimer exceptions do not suppress a separate affirmative claim.
    disclaimer = r"\b(?:\u043d\u0435 \u043f\u0440\u043e\u0433\u043d\u043e\u0437 \u043f\u043e\u0431\u0435\u0434\u044b|not a (?:live )?(?:match )?(?:win )?forecast)\b"
    if _FORECAST.search(re.sub(disclaimer, "disclaimer", text)) or _EXECUTED.search(text):
        return None, "forecast_or_execution"
    # Bind whole server-rendered records only. Adjacent text still has to pass
    # every verifier, and an altered digit no longer matches its record.
    canonical = {normalize(row["snippet"]) for row in facts.get("facts", [])}
    if canonical:
        text = "\n".join("verified observation" if line in canonical else line for line in text.split("\n"))
    text = registry.check_patch_changes(text)
    if text is None or "%" in text and not registry._scope_matches(text):
        return None, "scope_or_horizon"
    if not registry.bound(text):
        return None, "numeric_binding"
    if not registry.supported_mechanics(text):
        return None, "mechanic_support"
    # Only clocks already bound to structured records may bypass the generic number check.
    text = _CLOCK.sub("clock", re.sub(disclaimer, "disclaimer", text))
    enemy = re.compile(_ENEMY + (rf"|\b{re.escape(opponent)}\b" if opponent else ""), re.I)
    for clause in re.split(r"[.!?;\u3002\uff01\uff1f]", text):
        if _WARD.search(clause):
            return None, "vision_or_perspective"
        if not (re.search(_LOCATION, clause, re.I) or any(objective_events(clause))):
            continue
        for subject in enemy.finditer(clause):
            # A prepositional opponent is not the actor of a vision instruction.
            prefix, predicate = clause[:subject.start()], clause[subject.end():]
            if re.search(r"(?:against|\u043f\u0440\u043e\u0442\u0438\u0432|\u043f\u0440\u043e\u0442\u0438|contra|contre|gegen|przeciwko|对阵)\s*$", prefix, re.I):
                if not re.search(r"\b(?:is|are|was|were|has|have|spotted|hiding|warded)\b", predicate, re.I):
                    continue
            if _OBSERVATION.search(predicate) or re.search(r"\b(?:spotted|saw|found)\b", prefix, re.I):
                return None, "vision_or_perspective"
    # The shared checker treats a named team's river count as redacted.
    # Normalize only the neutral vision directive, retaining all team names and numbers.
    text = re.sub(r"\briver vision\b", "vision setup", text, flags=re.I)
    if "%" in text or _RATE.search(text):
        rates = grounded_fact_percentages(facts)
        tokens = _PERCENT.findall(text)
        if tokens:
            # The shared verifier rejects all percentages by design. Retain the surrounding
            # prose for its causal, perspective, activation and numeric checks.
            text = _PERCENT.sub(" rate ", text)
            if "%" in text or re.search(r"\d\s*(?:percent|pct|por ciento|prozent|\u043f\u0440\u043e\u0446\u0435\u043d\u0442|\u0432\u0456\u0434\u0441\u043e\u0442|\ud37c\uc13c\ud2b8)", text, re.I):
                return None, "numeric_binding"
        elif "%" in text or not rates or _PERCENT_WORD.search(text):
            return None, "numeric_binding"
    text = _STRUCTURE.sub("label", text)
    checked = registry.checked_numbers(text, question) if re.search(r"\d", text) else text
    return (checked, None) if checked else (None, "numeric_binding")
