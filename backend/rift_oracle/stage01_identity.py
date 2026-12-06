"""Bind a valid source-session roster before its first draft action."""
from collections import defaultdict
from hashlib import sha256

DRAFT_EVENTS = {"team-picked-character", "team-banned-character"}
# Exact identifier registered in KR-GRID-01 v2, hashed to keep provider keys local.
CLOUD9_ID_SHA256 = "80042fe163e5640f9f8ed7139e1a78214337f34c16f7dddc2c3260cd7a3f11d0"


def normalized(name):
    return " ".join(name.casefold().split())


def dated_cloud9_name(name, day):
    """Official naming announcements and applicable intervals are in the audit."""
    value = normalized(name)
    if value == "cloud9":
        return "2025-01-01" <= day <= "2026-12-31"
    if value == "cloud9 kia":
        # Day-only publications: admit from the next UTC calendar day.
        return "2025-01-15" <= day <= "2025-12-31" or "2026-01-21" <= day <= "2026-12-31"
    return False


def competition(event, day):
    league = event.partition(" - ")[0]
    if league.startswith("LTA ") and not "2025-01-25" <= day <= "2025-12-31":
        return "UNVERIFIED"
    if league == "LCS" and not "2026-01-24" <= day <= "2026-12-31":
        return "UNVERIFIED"
    return league


class PredraftTeams:
    def __init__(self):
        self.names = defaultdict(set)
        self.day = None
        self.invalid = False

    def observe(self, event, day):
        if self.day is not None:
            return
        if event["type"] in DRAFT_EVENTS:
            self.day = day
            return
        state = event.get("seriesState") or {}
        if any(game.get("draftActions") for game in state.get("games", ())):
            self.invalid = True
        seen = set()
        for team in state.get("teams", ()):
            team_id = team.get("id")
            if not isinstance(team_id, str) or not team_id or team_id in seen:
                self.invalid = True
                continue
            seen.add(team_id)
            names = self.names[team_id]
            if isinstance(team.get("name"), str) and team["name"].strip():
                names.add(normalized(team["name"]))

    def pair(self, map_ids):
        if (self.invalid or self.day is None or len(self.names) != 2 or len(map_ids) != 2
                or set(map_ids) != set(self.names)):
            return None
        return tuple(sorted(self.names))

    def cloud9_id(self, expected_digest=CLOUD9_ID_SHA256):
        if self.pair(self.names) is None:
            return None
        for team_id in self.names:
            if sha256(team_id.encode()).hexdigest() != expected_digest:
                continue
            if any(dated_cloud9_name(name, self.day) for other, names in self.names.items()
                   if other != team_id for name in names):
                return None
            return team_id
        return None
