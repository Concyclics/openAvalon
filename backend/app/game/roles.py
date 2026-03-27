from __future__ import annotations

from app.core.enums import Alignment, RoleName


DEFAULT_ROLE_SETS = {
    5: [
        (RoleName.MERLIN.value, Alignment.GOOD.value),
        (RoleName.PERCIVAL.value, Alignment.GOOD.value),
        (RoleName.LOYAL_SERVANT.value, Alignment.GOOD.value),
        (RoleName.ASSASSIN.value, Alignment.EVIL.value),
        (RoleName.MINION.value, Alignment.EVIL.value),
    ],
    6: [
        (RoleName.MERLIN.value, Alignment.GOOD.value),
        (RoleName.PERCIVAL.value, Alignment.GOOD.value),
        (RoleName.LOYAL_SERVANT.value, Alignment.GOOD.value),
        (RoleName.LOYAL_SERVANT.value, Alignment.GOOD.value),
        (RoleName.ASSASSIN.value, Alignment.EVIL.value),
        (RoleName.MINION.value, Alignment.EVIL.value),
    ],
}


QUEST_TEAM_SIZES = {
    5: [2, 3, 2, 3, 3],
    6: [2, 3, 4, 3, 4],
}


def get_role_set(player_count: int) -> list[tuple[str, str]]:
    if player_count not in DEFAULT_ROLE_SETS:
        raise ValueError("Only 5 or 6 players are supported in the MVP.")
    return DEFAULT_ROLE_SETS[player_count]


def get_team_size(player_count: int, round_number: int) -> int:
    sizes = QUEST_TEAM_SIZES[player_count]
    return sizes[max(0, min(round_number - 1, len(sizes) - 1))]

