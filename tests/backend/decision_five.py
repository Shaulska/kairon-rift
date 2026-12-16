"""Explicit starters for positive controls covering manual and both authored drafts."""
from rift_oracle.roster_rules import ROLES, confirm_lineup


def lineup():
    players = [
        {"player_id": role, "role": role, "champion_ids": pool}
        for role, pool in zip(ROLES, [
            ["C07", "C06"], ["C08", "C10"], ["C11", "C21"], ["C18", "C17"], ["C19", "C18"],
        ], strict=True)
    ]
    return dict(game_no=1, players=players, starter_ids=list(ROLES))


def confirm(state):
    confirm_lineup(state, state["workspace_id"], lineup(), actor_id="local-coach")
