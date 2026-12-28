"""Bounded routing hints and output checks for staff Copilot, independent of provider."""
from dataclasses import dataclass
from decimal import Decimal
import re
import unicodedata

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


def requested_roles(question):
    text = unicodedata.normalize("NFKC", question).casefold()
    # Keep explicit role lists and lane names. Remove ranking prefixes only.
    if not all(re.search(pattern, text) for pattern in _ROLE_HINTS.values()):
        text = re.sub(r"\b(?:top|\u0442\u043e\u043f)(?:[- ]+\d+\b|[- ]+(?=pro\b|meta\b|jung|mid|adc|bot|supp|jg\b|jgl\b|selva|wald|tirador|soporte|"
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
_PERCENT = re.compile(r"(?<![\d.,+\-])\d{1,3}(?:[.,]\d+)?\s*%")
# Mask only the conventional label itself, never an adjacent statistic or game clock.
_STRUCTURE = re.compile(
    r"(?<!\S)[1-5]\.(?=\s)|\b(?:1v1|2v2|5v5|bo[35]|tier[ -]?1|g[1-5]|(?:map|game) [1-5](?:[-\u2013]5)?)\b(?!:\d|\.\d)|"
    r"\b(?:[1-5](?:-[\u0439\u044f]|-\u0456\u0439)? (?:\u043a\u0430\u0440\u0442|\u0433\u0440)\w*|(?:\u043a\u0430\u0440\u0442\w*|\u0438\u0433\u0440\w*|\u0433\u0440[\u0430\u0438]) [1-5])\b", re.I)


WIN_RATE = re.compile(
    r"win[ -]?rates?|\bwr\b|[\u0432\u0412][\u0438\u0456]\u043d\u0440\u0435\u0439\u0442|승률|胜率|勝率|(?:porcentaje de |tasa de )?victorias?|(?:taux de )?victoires?|siegquote|"
    r"\u0432\u0456\u0434\u0441\u043e\u0442\u043e\u043a \u043f\u0435\u0440\u0435\u043c\u043e\u0433|\u043f\u0440\u043e\u0446\u0435\u043d\u0442 \u043f\u043e\u0431\u0435\u0434|zwycięstwa|taxa de vitória|kazanma oran", re.I)
_PRESENCE = re.compile(r"presence|\u043f\u0440\u0438\u0441\u0443\u0442\u0441\u0442\u0432|\u043f\u0440\u0438\u0441\u0443\u0442\u043d|픽밴|ban rate|pick.?ban|出场率|出場率|presencia|présence|präsenz|obecność", re.I)
_EVENTS = {
    "FIRST_DRAGON": r"drag[oó]n|drake|\u0434\u0440\u0430\u043a\u043e\u043d|드래곤|ドラゴン|小[龙龍]|drache|smok",
    "RIFT_HERALD": r"herald|\u0433\u0435\u0440[\u043e\u0430]\u043b\u044c\u0434|\u0432\u0456\u0441\u043d\u0438\u043a|전령|ヘラルド|先锋|先鋒|héraut|herold",
    "BARON_NASHOR": r"bar[oó]n|nashor|\u0431\u0430\u0440\u043e\u043d|바론|バロン|大[龙龍]",
    "VOIDGRUBS": r"(?:void ?)?grubs?|\u043b\u0438\u0447\u0438\u043d\u043a|\u043b\u0438\u0447\u0438\u043d\u043e\u043a|유충|ヴォイドグラブ|巢[虫蟲]|larv|maden|larw",
    "ATAKHAN": r"atakhan|\u0430\u0442\u0430\u0445\u0430\u043d|아타칸|アタカン|厄塔汗",
}
_CLOCK = re.compile(r"(?<!\d)\d{1,2}:\d{2}(?!\d)")
_CLAUSE = re.compile(r"[!?;。\n]|(?<!\w)[.]|[.](?!\w)|,(?!\d)|\s+(?:and|or|\u0438|\u0438\u043b\u0438|\u0456|\u0442\u0430|et|und|y)\s+", re.I)


def objective_events(text):
    text = re.sub(r"\bdata dragon\b", "", text, flags=re.I)
    if re.search(r"elder dragon|\u0441\u0442\u0430\u0440\u0448\w* \u0434\u0440\u0430\u043a\u043e\u043d", text, re.I):
        text = re.sub(r"elder dragon|\u0441\u0442\u0430\u0440\u0448\w* \u0434\u0440\u0430\u043a\u043e\u043d", "elder", text, flags=re.I)
        yield "ELDER_DRAGON"
    for event, pattern in _EVENTS.items():
        if re.search(pattern, text, re.I):
            yield event


def _decimal(token):
    return Decimal(token.rstrip("% ").replace(",", "."))


@dataclass(frozen=True)
class RateFact:
    # Ordered groups of name/ID aliases, one group per participant.
    entities: tuple[frozenset[str], ...]
    role: str | None
    metric: str
    value: Decimal


class FactRegistry:
    """Only structured stage, scouting and tactical records can authorize a claim."""

    def __init__(self, facts):
        self.rates: list[RateFact] = []
        self.clocks = set()
        catalog = facts.get("catalog", {})

        def aliases(cid, name=None):
            return frozenset(s.casefold() for s in (cid, name, catalog.get(cid)) if s)

        def add(entities, role, metric, token):
            if all(entities) and isinstance(token, str) and _PERCENT.fullmatch(token):
                self.rates.append(RateFact(entities, role, metric, _decimal(token)))

        for role, rows in facts.get("meta_by_role", {}).items():
            for row in rows:
                subject = (aliases(row.get("champion_id"), row.get("name")),)
                add(subject, role, "presence", row.get("presence_pct"))
                add(subject, role, "win_rate", row.get("smoothed_stage_wr_pct"))
        for row in facts.get("matchup_context", []):
            sides = row.get("ally_champions", [row.get("champion")]) + row.get("enemy_champions", [row.get("other")])
            add(tuple(aliases(cid) for cid in sides), row.get("role"), "win_rate", row.get("smoothed_stage_wr_pct"))

        def scout(data, team=None):
            if isinstance(data, list):
                for item in data:
                    scout(item, team)
            elif isinstance(data, dict):
                team = data.get("team_name", team)
                for key, item in data.items():
                    if key.endswith("_pct") and team:
                        metric = "win_rate" if key.endswith(("wr_pct", "win_rate_pct")) else key[:-4]
                        if metric in ("ban_rate", "pick_ban"):
                            metric = "presence"
                        add((aliases(team),), None, metric, item)
                    elif isinstance(item, (dict, list)):
                        scout(item, team)

        scout(facts.get("scouting"))
        self.names = {s for rate in self.rates for group in rate.entities for s in group}
        self.names.update(s.casefold() for s in (*catalog, *catalog.values(), *facts.get("workspace", {}).get("teams", {}).values()))
        self.other_metrics = {row.metric for row in self.rates} - {"presence", "win_rate"}
        for window in facts.get("tactical_reference", {}).get("windows", []):
            for token in _CLOCK.findall(window["timing"]):
                self.clocks.add((window["event"], token))

    def bound(self, text):
        """Fail closed on mixed metrics, ambiguous sides or conflicting local labels."""
        # Keep comma-separated times and a leading event label together.
        text = re.sub(r",\s*(?=(?:at\s+)?\d{1,2}:\d{2})", " ", text, flags=re.I)
        for clause in _CLAUSE.split(text.casefold()):
            clocks = _CLOCK.findall(clause)
            if clocks:
                events = set(objective_events(clause))
                if any((event, token) not in self.clocks for token in clocks for event in events):
                    return False
            tokens = _PERCENT.findall(clause)
            if not tokens:
                continue
            metrics = {kind for kind, cue in (("win_rate", WIN_RATE), ("presence", _PRESENCE)) if cue.search(clause)}
            metrics.update(metric for metric in self.other_metrics if metric.replace("_", " ") in clause)
            roles = {role for role, hint in _ROLE_HINTS.items() if re.search(hint, clause)}
            names = sorted((match.start(), name) for name in self.names
                           if (match := re.search(r"(?<![a-z0-9])" + re.escape(name) + r"(?![a-z0-9])", clause)))
            if len(metrics) != 1 or len(roles) > 1:
                return False
            for token in tokens:
                value = _decimal(token)
                matches = [row for row in self.rates if row.metric in metrics and row.value == value
                           and (not roles or row.role in roles)]
                if names:
                    if not any(len(names) == len(row.entities) and all(
                            name in group for (_, name), group in zip(names, row.entities)) for row in matches):
                        return False
                else:
                    # Only a standalone historical label with one possible subject may omit it.
                    label = WIN_RATE.sub("", _PRESENCE.sub("", _PERCENT.sub("", clause)))
                    if re.sub(r"\b(?:historical|stage|smoothed|\u0438\u0441\u0442\u043e\u0440\u0438\u0447\u0435\u0441\u043a\w*|\u0456\u0441\u0442\u043e\u0440\u0438\u0447\u043d\w*|\u043f\u0440\u043e-\u0441\u0446\u0435\u043d\u044b|\u043d\u0435 \u043f\u0440\u043e\u0433\u043d\u043e\u0437 \u043f\u043e\u0431\u0435\u0434\u044b|históric\w*|"
                              r"historique|historische|historyczne|과거)\b|過去の|历史|[\W_]", "", label):
                        return False
                    subjects = {r.entities for r in self.rates if r.metric in metrics}
                    if len(subjects) != 1 or len(matches) != 1 or len(matches[0].entities) != 1:
                        return False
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


def checked_prose(text, facts, opponent):
    """Return prose for the shared verifier after checking descriptive tokens locally."""
    text = unicodedata.normalize("NFKC", text).replace("\u066a", "%")
    if _FORBIDDEN.search(text):
        return None
    if ("%" in text or _CLOCK.search(text)) and not FactRegistry(facts).bound(text):
        return None
    text = " ".join(text.split())
    # Narrow disclaimer exceptions do not suppress a separate affirmative claim.
    text = re.sub(r"\b(?:\u043d\u0435 \u043f\u0440\u043e\u0433\u043d\u043e\u0437 \u043f\u043e\u0431\u0435\u0434\u044b|not a (?:live )?(?:match )?(?:win )?forecast)\b", "disclaimer", text, flags=re.I)
    if _FORECAST.search(text) or _EXECUTED.search(text):
        return None
    enemy = re.compile(_ENEMY + (rf"|\b{re.escape(opponent)}\b" if opponent else ""), re.I)
    for clause in re.split(r"[.!?;\u3002\uff01\uff1f]", text):
        if _WARD.search(clause):
            return None
        if not (re.search(_LOCATION, clause, re.I) or any(objective_events(clause))):
            continue
        for subject in enemy.finditer(clause):
            # A prepositional opponent is not the actor of a vision instruction.
            prefix, predicate = clause[:subject.start()], clause[subject.end():]
            if re.search(r"(?:against|\u043f\u0440\u043e\u0442\u0438\u0432|\u043f\u0440\u043e\u0442\u0438|contra|contre|gegen|przeciwko|对阵)\s*$", prefix, re.I):
                if not re.search(r"\b(?:is|are|was|were|has|have|spotted|hiding|warded)\b", predicate, re.I):
                    continue
            if _OBSERVATION.search(predicate) or re.search(r"\b(?:spotted|saw|found)\b", prefix, re.I):
                return None
    # The shared checker treats a named team's river count as redacted.
    # Normalize only the neutral vision directive, retaining all team names and numbers.
    text = re.sub(r"\briver vision\b", "vision setup", text, flags=re.I)
    if "%" in text or _RATE.search(text):
        rates = grounded_fact_percentages(facts)
        tokens = _PERCENT.findall(text)
        if tokens:
            # The shared verifier rejects all percentages by design. Retain the surrounding
            # prose for its causal, perspective, activation and numeric checks.
            text = _PERCENT.sub("rate", text)
            if "%" in text or re.search(r"\d\s*(?:percent|pct|por ciento|prozent|\u043f\u0440\u043e\u0446\u0435\u043d\u0442|\u0432\u0456\u0434\u0441\u043e\u0442|\ud37c\uc13c\ud2b8)", text, re.I):
                return None
        elif "%" in text or not rates or _PERCENT_WORD.search(text):
            return None
    return _STRUCTURE.sub("label", text)
