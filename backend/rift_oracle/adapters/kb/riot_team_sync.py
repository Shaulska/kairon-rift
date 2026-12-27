# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only
"""One consenting player's competitive preparation. Never a KB ingestion source."""
from collections import Counter
from datetime import UTC, datetime, timedelta
from itertools import zip_longest
from pathlib import Path
import time
from typing import get_args

from ...clash_sync_models import Queue, RiotPlayerPoolSummary, RiotPoolPick
from ..riot_catalog import read_catalog
from .riot_soloq import RiotMatchV5Client, _request, _segment, _text

REGIONS = {
    "na1": "americas", "br1": "americas", "la1": "americas", "la2": "americas",
    "euw1": "europe", "eun1": "europe", "tr1": "europe", "ru": "europe",
    "kr": "asia", "jp1": "asia", "oc1": "sea", "ph2": "sea", "sg2": "sea",
    "th2": "sea", "tw2": "sea", "vn2": "sea",
}
QUEUES = get_args(Queue)
WINDOW = timedelta(days=30)


def _number(value):
    if type(value) is not int or value < 0:
        raise ValueError("Invalid Riot count or timestamp.")
    return value


def _rows(data):
    if not isinstance(data, list) or any(not isinstance(item, dict) for item in data):
        raise ValueError("Invalid Riot list.")
    return data


class RiotTeamSyncClient:
    """One bounded sync per instance. Propagate 429 without retrying inside the HTTP request."""

    def __init__(self, *, base_url=None, timeout=18):
        self._transport = RiotMatchV5Client(base_url=base_url, max_retries=0, timeout=timeout)
        self._deadline = time.monotonic() + timeout
        self.cutoff = datetime.now(UTC)

    def _get(self, platform, path, *, regional=False):
        if platform not in REGIONS:
            raise ValueError("Unsupported Riot platform.")
        route = REGIONS[platform] if regional else platform
        return _request(self._transport, path, route, self._deadline)

    def resolve_account(self, game_name, tag_line, platform):
        data = self._get(platform, f"/riot/account/v1/accounts/by-riot-id/{_segment(game_name)}/{_segment(tag_line)}",
                         regional=True)
        account = {key: _text(data[key]) for key in ("puuid", "gameName", "tagLine")}
        if any(account["puuid"] in account[field] for field in ("gameName", "tagLine")):
            raise ValueError("Unexpected account identifier in public fields.")
        if (account["gameName"].casefold(), account["tagLine"].casefold()) != (game_name.casefold(), tag_line.casefold()):
            raise ValueError("Riot account mismatch.")
        return account

    def fetch_top_mastery(self, puuid, platform, count=10):
        if type(count) is not int:
            raise ValueError("Invalid mastery count.")
        count = max(1, min(10, count))
        data = self._get(platform, f"/lol/champion-mastery/v4/champion-masteries/by-puuid/{_segment(puuid)}/top?count={count}")
        return [{key: _number(row[key]) for key in ("championId", "championLevel", "championPoints", "lastPlayTime")}
                for row in _rows(data)[:count]]

    def list_competitive_match_ids(self, puuid, platform, queues=QUEUES, days=30, count_per_queue=10):
        if (not queues or any(type(q) is not int or q not in QUEUES for q in queues)
                or type(days) is not int or not 1 <= days <= 30
                or type(count_per_queue) is not int or not 1 <= count_per_queue <= 20):
            raise ValueError("Invalid competitive match query.")
        start = int((self.cutoff - timedelta(days=days)).timestamp())
        groups = []
        for q in dict.fromkeys(queues):
            ids = self._get(platform, f"/lol/match/v5/matches/by-puuid/{_segment(puuid)}/ids"
                            f"?queue={q}&startTime={start}&count={count_per_queue}", regional=True)
            if not isinstance(ids, list):
                raise ValueError("Invalid Riot match list.")
            groups.append([_text(mid) for mid in ids[:count_per_queue]])
        # Interleave newest-first lists so a busy ranked queue cannot crowd out Clash.
        return list(dict.fromkeys(mid for batch in zip_longest(*groups) for mid in batch if mid))[:20]

    def fetch_match_summary(self, match_id, platform, target_puuid):
        data = self._get(platform, "/lol/match/v5/matches/" + _segment(match_id), regional=True)
        info = data["info"]
        queue = _number(info["queueId"])
        if queue not in QUEUES or data.get("metadata", {}).get("matchId", match_id) != match_id:
            raise ValueError("Unexpected match or queue.")
        player, = (row for row in _rows(info["participants"]) if row.get("puuid") == target_puuid)
        if type(player["win"]) is not bool or not isinstance(player["teamPosition"], str):
            raise ValueError("Invalid match result.")
        return dict(championId=_number(player["championId"]), championName=_text(player["championName"]),
                    teamPosition=player["teamPosition"], queueId=queue, win=player["win"],
                    gameVersion=_text(info["gameVersion"]), gameStartTimestamp=_number(info["gameStartTimestamp"]))

    def fetch_clash_player_context(self, puuid, platform):
        players = _rows(self._get(platform, "/lol/clash/v1/players/by-puuid/" + _segment(puuid)))
        team = None
        identifiers = {puuid}
        for player in players:
            if player.get("puuid", puuid) != puuid or not player.get("teamId"):
                continue
            team_id = player["teamId"]
            data = self._get(platform, "/lol/clash/v1/teams/" + _segment(team_id))
            members = _rows(data["players"])
            if data.get("id", team_id) != team_id or not any(p.get("puuid") == puuid for p in members):
                raise ValueError("Unconfirmed team membership.")
            identifiers.update(_text(p["puuid"]) for p in members if p.get("puuid"))
            team = dict(name=_text(data["name"]), tier=_number(data["tier"]), position=_text(player["position"]),
                        member_count=len(members))
            break
        tournaments = []
        for event in _rows(self._get(platform, "/lol/clash/v1/tournaments")):
            for phase in _rows(event["schedule"]):
                start = _number(phase["startTime"])
                if not phase.get("cancelled") and start >= self.cutoff.timestamp() * 1000:
                    tournaments.append(dict(theme=_text(event["nameKey"]), start_time_ms=start))
        context = dict(active_clash_team=team, tournaments=sorted(tournaments, key=lambda t: t["start_time_ms"])[:10])
        labels = [t["theme"] for t in context["tournaments"]]
        if team:
            labels.extend([team["name"], team["position"]])
        if any(uid in label for uid in identifiers for label in labels):
            raise ValueError("Unexpected account identifier in Clash context.")
        return context

    def pool_summary(self, puuid, platform, catalog_path: Path) -> RiotPlayerPoolSummary:
        catalog = read_catalog(catalog_path)
        by_key = {int(c.key): c.id for c in catalog.champions}
        if not by_key:
            raise ValueError("Champion catalog unavailable.")
        mastery = {row["championId"]: (i, row) for i, row in enumerate(self.fetch_top_mastery(puuid, platform), 1)}
        games = Counter()
        for mid in self.list_competitive_match_ids(puuid, platform):
            match = self.fetch_match_summary(mid, platform, puuid)
            if (self.cutoff - WINDOW).timestamp() * 1000 <= match["gameStartTimestamp"] <= self.cutoff.timestamp() * 1000:
                games[match["championId"]] += 1
        picks = []
        ids = games.keys() | mastery.keys()
        for cid in ids & by_key.keys():
            rank, row = mastery.get(cid, (None, {}))
            n = games[cid]
            level = row.get("championLevel")
            if n >= 5 or (n >= 3 and level is not None and level >= 7):
                tier = "SIGNATURE"
            elif n >= 2 or (n and rank is not None and rank <= 5):
                tier = "COMFORT"
            else:
                tier = "PRACTICING"
            picks.append(RiotPoolPick(champion_id=by_key[cid], tier=tier, recent_games=n, mastery_rank=rank,
                                      mastery_level=level, mastery_points=row.get("championPoints"),
                                      last_play_time_ms=row.get("lastPlayTime")))
        picks.sort(key=lambda p: (("SIGNATURE", "COMFORT", "PRACTICING").index(p.tier),
                                  -p.recent_games, p.mastery_rank or 11, p.champion_id))
        return RiotPlayerPoolSummary(
            source="RIOT_OWN_TEAM_OPT_IN", queues_included=list(QUEUES), window_days=30,
            synced_at_utc=self.cutoff.isoformat(), expires_at_utc=(self.cutoff + WINDOW).isoformat(),
            predictive_model_status="MODEL_NOT_ADMITTED", catalog_version=catalog.version,
            matches_sampled=games.total(), unresolved_champions=len(ids - by_key.keys()), champions=picks,
            **self.fetch_clash_player_context(puuid, platform),
        )
