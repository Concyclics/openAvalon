from __future__ import annotations

from app.game.roles import get_team_size


def next_leader_seat(current: int, player_count: int) -> int:
    return (current + 1) % player_count


def required_team_size(player_count: int, round_number: int) -> int:
    return get_team_size(player_count, round_number)

