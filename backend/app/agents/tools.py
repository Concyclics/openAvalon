from __future__ import annotations

import json


ACTION_TOOL_MAP = {
    "propose_team": "propose_team",
    "cast_vote": "vote",
    "submit_quest_action": "quest_action",
    "choose_assassination_target": "assassinate",
}


def build_action_tools(agent_input: dict) -> list[dict]:
    allowed = set(agent_input.get("allowed_actions", []))
    player_ids = [player["player_id"] for player in agent_input.get("players", [])]
    team_size = agent_input["public_state"].get("team_size", 2)
    tools: list[dict] = []

    if "propose_team" in allowed:
        tools.append(
            {
                "type": "function",
                "function": {
                    "name": "propose_team",
                    "description": f"Choose exactly {team_size} player ids for the quest team.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "team": {
                                "type": "array",
                                "items": {"type": "string", "enum": player_ids},
                                "minItems": team_size,
                                "maxItems": team_size,
                                "uniqueItems": True,
                            }
                        },
                        "required": ["team"],
                        "additionalProperties": False,
                    },
                },
            }
        )
    if "vote" in allowed:
        tools.append(
            {
                "type": "function",
                "function": {
                    "name": "cast_vote",
                    "description": "Cast an Avalon team vote.",
                    "parameters": {
                        "type": "object",
                        "properties": {"vote": {"type": "string", "enum": ["approve", "reject"]}},
                        "required": ["vote"],
                        "additionalProperties": False,
                    },
                },
            }
        )
    if "quest_action" in allowed:
        tools.append(
            {
                "type": "function",
                "function": {
                    "name": "submit_quest_action",
                    "description": "Submit the hidden quest result.",
                    "parameters": {
                        "type": "object",
                        "properties": {"action": {"type": "string", "enum": ["success", "fail"]}},
                        "required": ["action"],
                        "additionalProperties": False,
                    },
                },
            }
        )
    if "assassinate" in allowed:
        tools.append(
            {
                "type": "function",
                "function": {
                    "name": "choose_assassination_target",
                    "description": "Choose one player to assassinate.",
                    "parameters": {
                        "type": "object",
                        "properties": {"target_player_id": {"type": "string", "enum": player_ids}},
                        "required": ["target_player_id"],
                        "additionalProperties": False,
                    },
                },
            }
        )
    return tools


def parse_tool_arguments(arguments) -> dict:
    if arguments is None:
        return {}
    if isinstance(arguments, dict):
        return arguments
    if isinstance(arguments, str) and arguments.strip():
        return json.loads(arguments)
    return {}


def extract_tool_name_and_arguments(tool_calls: list[dict]) -> tuple[str | None, dict]:
    if not tool_calls:
        return None, {}
    first = tool_calls[0]
    function = first.get("function", {}) if isinstance(first, dict) else getattr(first, "function", None)
    if function is None:
        return None, {}
    name = function.get("name") if isinstance(function, dict) else getattr(function, "name", None)
    arguments = function.get("arguments") if isinstance(function, dict) else getattr(function, "arguments", None)
    return name, parse_tool_arguments(arguments)


def map_tool_call_to_action(tool_name: str | None, tool_arguments: dict) -> dict:
    if tool_name == "propose_team":
        return {"type": "propose_team", "value": tool_arguments.get("team", [])}
    if tool_name == "cast_vote":
        return {"type": "vote", "value": tool_arguments.get("vote")}
    if tool_name == "submit_quest_action":
        return {"type": "quest_action", "value": tool_arguments.get("action")}
    if tool_name == "choose_assassination_target":
        return {"type": "assassinate", "value": tool_arguments.get("target_player_id")}
    return {"type": "noop", "value": None}


def validate_agent_action(action: dict, allowed_actions: list[str], agent_input: dict | None = None) -> bool:
    action_type = action.get("type")
    if action_type not in allowed_actions:
        return False
    if agent_input is None:
        return True

    players = {player["player_id"] for player in agent_input.get("players", [])}
    if action_type == "propose_team":
        team = action.get("value")
        team_size = agent_input["public_state"].get("team_size", 0)
        return isinstance(team, list) and len(team) == team_size and len(set(team)) == team_size and all(member in players for member in team)
    if action_type == "vote":
        return action.get("value") in {"approve", "reject"}
    if action_type == "quest_action":
        value = action.get("value")
        if value not in {"success", "fail"}:
            return False
        if value == "fail" and agent_input.get("role") not in {"Assassin", "Minion", "Morgana", "Mordred", "Oberon"}:
            return False
        return True
    if action_type == "assassinate":
        target = action.get("value")
        return isinstance(target, str) and target in players and target != agent_input.get("agent_id")
    if action_type == "speak":
        return isinstance(action.get("value"), str) and bool(action.get("value").strip())
    return True
