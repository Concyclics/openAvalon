from __future__ import annotations

from app.core.enums import Alignment, GamePhase, RoleName


def choose_vote(view: dict, alignment: str) -> str:
    team = view.get("proposal_team", [])
    role_hints = set(view.get("private_state", {}).get("role_hints", []))
    if not team:
        return "reject"
    if alignment == Alignment.EVIL.value:
        return "approve" if any(player_id in role_hints for player_id in team) else "reject"
    return "reject" if any(player_id in role_hints for player_id in team) else "approve"


def choose_quest_action(alignment: str) -> str:
    return "fail" if alignment == Alignment.EVIL.value else "success"


def choose_assassination(view: dict) -> str:
    hints = view.get("private_state", {}).get("role_hints", [])
    if hints:
        return hints[0]
    players = [player["player_id"] for player in view.get("players", []) if player["player_id"] != view["agent_id"]]
    return players[0] if players else view["agent_id"]


def build_speech(view: dict, alignment: str, vote: str | None = None) -> str:
    phase = view["public_state"]["phase"]
    if phase == GamePhase.DISCUSSION.value:
        team = ", ".join(view["public_state"].get("proposal_team", [])) or "no one"
        if view.get("role") == RoleName.MERLIN.value:
            return f"I am watching the team carefully. Current proposal: {team}."
        return f"My read is still evolving. Current proposal: {team}."
    if vote:
        return f"I am voting {vote} on this team."
    return "I am ready for the next step."
