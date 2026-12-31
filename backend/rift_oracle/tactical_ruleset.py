"""Curated Summoner's Rift planning anchors, independent of match and realm evidence."""
import re

from .http_models import TacticalPhaseAnchor, TacticalRulesetResponse, TacticalWindowItem


# Public regime examples from Riot's patch 25.09 and 26.1 notes. See FIRST_SLICE_API.
_WINDOWS = (
    TacticalWindowItem(event="MINION_WAVES", timing="00:30 on 26.1, previously 01:05",
                       note="Every 30s early. On 26.1 the interval drops to 25s at 14:00 and 20s at 30:00."),
    TacticalWindowItem(event="LEVEL_2", timing="~01:55–02:15 with the 01:05 start",
                       note="Watch second-wave melee deaths and shared bot experience. Recheck XP on faster starts."),
    TacticalWindowItem(event="LEVEL_3_CRASH", timing="~03:15–03:30 with the 01:05 start",
                       note="Check actual levels and wave position before planning a crash or recall."),
    TacticalWindowItem(event="FIRST_SCUTTLE", timing="02:55 on 26.1, previously 03:30",
                       note="The older 03:15–03:30 first full clear window depends on pathing and lane priority."),
    TacticalWindowItem(event="RECALL", timing="8s base channel",
                       note="Allow for interrupts and empowered recalls. Budget shopping and return travel separately."),
    TacticalWindowItem(event="HOMEGUARD", timing="Leaving base",
                       note="On 26.1 the boost ends at the lane endpoint, on entering jungle or in combat."),
    TacticalWindowItem(event="FIRST_DRAGON", timing="05:00",
                       note="Allow 05:00 after each elemental kill until Soul. Check the pit timer."),
    TacticalWindowItem(event="VOIDGRUBS", timing="06:00–08:00 by patch regime",
                       note="Patch 25.09 moved the spawn from 06:00 to 08:00 and removed the second encounter."),
    TacticalWindowItem(event="TURRET_PLATES", timing="14:00 fall in older regimes only",
                       note="Plates persist on 26.1. Outer turret rewards begin declining at 11:00."),
    TacticalWindowItem(event="RIFT_HERALD", timing="14:00–16:00 transition",
                       note="Patch 25.09 set spawn to 15:00. Check top waves and the actual pit state."),
    TacticalWindowItem(event="BARON_NASHOR", timing="20:00 on 26.1, previously 25:00",
                       note="Allow 06:00 after a kill. Confirm the next spawn before moving vision."),
    TacticalWindowItem(event="DRAGON_SOUL", timing="Fourth elemental dragon for one team",
                       note="Use confirmed team dragon counts to identify Soul point."),
    TacticalWindowItem(event="ELDER_DRAGON", timing="06:00 after Soul",
                       note="Allow 06:00 after each Elder kill. Confirm the pit timer before committing."),
)

_PHASES = (
    TacticalPhaseAnchor(phase="EARLY_GAME", timing="00:00–14:00",
                        focus="Compare lane priority, first clears and recall windows."),
    TacticalPhaseAnchor(phase="MID_GAME", timing="14:00–25:00",
                        focus="Check side waves and reset costs before choosing a rotation."),
    TacticalPhaseAnchor(phase="LATE_GAME", timing="25:00+",
                        focus="Compare Baron and dragon pressure with base defense."),
    TacticalPhaseAnchor(phase="OBJECTIVE_SETUP", timing="-01:00",
                        focus="One minute before a verified spawn, check wards and wave setup or plan a trade."),
)


def objective_seconds(patch: str | None) -> dict[str, int]:
    """Patch anchors in game seconds. The second Drake is the earliest rehearsal case."""
    if patch == "fixture-2":
        patch = "26.1"
    if not patch or not re.fullmatch(r"\d{1,3}\.\d{1,2}", patch):
        return {}
    version = tuple(map(int, patch.split(".")))
    if version < (25, 1):
        return {}
    modern = version >= (25, 9)
    first_drake, respawn = 300, 300
    return {
        "FIRST_SCUTTLE": 175 if version >= (26, 1) else 210,
        "FIRST_DRAGON": first_drake, "SECOND_DRAGON": first_drake + respawn,
        "VOIDGRUBS": 480 if modern else 360,
        "RIFT_HERALD": 900 if modern else 960,
        "BARON_NASHOR": 1200 if modern else 1500,
    }


def clock(seconds: int) -> str:
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


def tactical_ruleset(patch: str | None = None) -> TacticalRulesetResponse:
    seconds = objective_seconds(patch)
    notes = {
        "FIRST_SCUTTLE": "Check clear paths and lane priority before contesting.",
        "VOIDGRUBS": "Check the upper pit, wave states and available vision.",
        "RIFT_HERALD": "Check top waves and the actual pit state.",
    }
    windows = []
    for item in _WINDOWS:
        if item.event in seconds:
            item = item.model_copy(update={"timing": clock(seconds[item.event]), "note": notes.get(item.event, item.note)})
        windows.append(item)
        if item.event == "FIRST_DRAGON" and seconds:
            windows.append(TacticalWindowItem(
                event="SECOND_DRAGON", timing=clock(seconds["SECOND_DRAGON"]),
                note="Earliest rehearsal only. Add 05:00 to the confirmed first kill and check the pit timer."))

    return TacticalRulesetResponse(
        version="SR-2026.12.31-v2", patch=patch, provenance="curated_competitive_reference",
        verification_note="Verify exact spawn timers against the live tournament realm patch.",
        windows=tuple(windows), phases=_PHASES,
    )
