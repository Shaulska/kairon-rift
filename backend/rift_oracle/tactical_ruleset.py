"""Curated Summoner's Rift planning anchors, independent of match and realm evidence."""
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


def tactical_ruleset(patch: str | None = None) -> TacticalRulesetResponse:
    # Echo the requested label for context only. It cannot verify event-specific applicability.
    return TacticalRulesetResponse(
        version="SR-2026.12.28-v1", patch=patch, provenance="curated_competitive_reference",
        verification_note="Verify exact spawn timers against the live tournament realm patch.",
        windows=_WINDOWS, phases=_PHASES,
    )
