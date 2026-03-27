from __future__ import annotations

from app.core.enums import GamePhase


def phase_allows_action(phase: str, action: str) -> bool:
    mapping = {
        GamePhase.LEADER_PROPOSAL.value: {"propose_team"},
        GamePhase.DISCUSSION.value: {"speak"},
        GamePhase.VOTE.value: {"vote"},
        GamePhase.QUEST_EXECUTION.value: {"quest_action"},
        GamePhase.ASSASSINATION.value: {"assassinate"},
    }
    return action in mapping.get(phase, set())

