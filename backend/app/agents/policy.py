from __future__ import annotations

from app.agents.planner import build_speech, choose_assassination, choose_quest_action, choose_vote
from app.core.enums import GamePhase


def heuristic_decision(agent_input: dict) -> dict:
    role = agent_input["role"]
    alignment = "evil" if role in {"Assassin", "Minion", "Morgana", "Mordred", "Oberon"} else "good"
    action = {"type": "noop", "value": None}
    vote = None

    phase = agent_input["public_state"]["phase"]
    if phase == GamePhase.LEADER_PROPOSAL.value:
        candidates = [p["player_id"] for p in agent_input["players"]]
        team_size = agent_input["public_state"].get("team_size", 2)
        action = {"type": "propose_team", "value": candidates[:team_size]}
    elif phase == GamePhase.DISCUSSION.value:
        action = {"type": "speak", "value": build_speech(agent_input, alignment)}
    elif phase == GamePhase.VOTE.value:
        vote = choose_vote(agent_input, alignment)
        action = {"type": "vote", "value": vote}
    elif phase == GamePhase.QUEST_EXECUTION.value:
        action = {"type": "quest_action", "value": choose_quest_action(alignment)}
    elif phase == GamePhase.ASSASSINATION.value:
        action = {"type": "assassinate", "value": choose_assassination(agent_input)}

    reasoning = f"{role} heuristic fallback selected {action['type']}."
    return {
        "reasoning_trace": reasoning,
        "action": action,
        "speech": build_speech(agent_input, alignment, vote=vote) if action["type"] != "speak" else action["value"],
        "confidence": 0.25,
    }
