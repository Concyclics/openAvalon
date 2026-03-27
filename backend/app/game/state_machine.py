from __future__ import annotations

from app.core.enums import GamePhase


STATE_SEQUENCE = [
    GamePhase.ROLE_REVEAL,
    GamePhase.ROUND_START,
    GamePhase.LEADER_PROPOSAL,
    GamePhase.DISCUSSION,
    GamePhase.VOTE,
    GamePhase.VOTE_RESULT,
    GamePhase.QUEST_EXECUTION,
    GamePhase.QUEST_RESULT,
    GamePhase.ASSASSINATION,
    GamePhase.GAME_OVER,
]


def next_round_entry() -> GamePhase:
    return GamePhase.ROUND_START

