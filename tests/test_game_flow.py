from __future__ import annotations

from app.agents.provider import OpenAIChatProvider


def fill_room(client, room_id: str, count: int = 5) -> None:
    for idx in range(1, count):
        player_id = f"p{idx + 1}"
        player_type = "agent" if idx >= 2 else "human"
        client.post(
            f"/api/rooms/{room_id}/join",
            json={"player_id": player_id, "display_name": player_id, "player_type": player_type, "seat_index": idx},
        )
    room = client.get(f"/api/rooms/{room_id}").json()
    for seat in room["seats"]:
        if seat["player_id"] != room["host_id"]:
            client.post(f"/api/rooms/{room_id}/ready", json={"player_id": seat["player_id"], "ready": True})


def test_room_lifecycle_and_public_view(client):
    room = client.post("/api/rooms", json={"name": "Arena", "host_id": "host_1", "config": {"player_count": 5}}).json()
    fill_room(client, room["id"], 5)
    start = client.post(f"/api/rooms/{room['id']}/start", json={"requested_by": "host_1"}).json()
    game = client.get(f"/api/games/{start['game_id']}").json()

    assert game["phase"] in {"DISCUSSION", "VOTE", "LEADER_PROPOSAL"}
    assert len(game["players"]) == 5
    assert game["quest_score"]["success"] == 0


def test_visibility_and_replay(client):
    room = client.post("/api/rooms", json={"name": "Arena", "host_id": "host_1", "config": {"player_count": 5}}).json()
    fill_room(client, room["id"], 5)
    start = client.post(f"/api/rooms/{room['id']}/start", json={"requested_by": "host_1"}).json()
    game_id = start["game_id"]

    public_view = client.get(f"/api/games/{game_id}").json()
    player_view = client.get(f"/api/games/{game_id}/player/host_1").json()
    god_view = client.get(f"/api/games/{game_id}/god").json()
    replay = client.get(f"/api/games/{game_id}/replay").json()

    assert all(player["role_hint"] is None for player in public_view["players"])
    assert player_view["role"] is not None
    assert god_view["roles"]
    assert replay["events"]


def test_agent_logs_and_fallback_when_provider_unavailable(client, monkeypatch):
    def failing_complete(self, messages, model_name, tools=None, tool_choice=None):
        raise ValueError("provider unavailable")

    monkeypatch.setattr(OpenAIChatProvider, "complete", failing_complete)
    room = client.post("/api/rooms", json={"name": "Arena", "host_id": "host_1", "config": {"player_count": 5}}).json()
    fill_room(client, room["id"], 5)
    start = client.post(f"/api/rooms/{room['id']}/start", json={"requested_by": "host_1"}).json()
    game_id = start["game_id"]
    game = client.get(f"/api/games/{game_id}").json()
    team = [player["player_id"] for player in game["players"][: game["required_team_size"]]]
    client.post(f"/api/games/{game_id}/proposal", json={"player_id": "host_1", "team": team})
    client.post(f"/api/games/{game_id}/speech", json={"player_id": "host_1", "speech": "host turn"})
    client.post(f"/api/games/{game_id}/speech", json={"player_id": "p2", "speech": "p2 turn"})

    logs = client.get("/api/agents/p3/logs", params={"game_id": game_id}).json()

    assert logs["logs"]
    assert any(log["fallback_used"] for log in logs["logs"])


def test_experiment_endpoint_returns_summary(client, monkeypatch):
    def fake_complete(self, messages, model_name, tools=None, tool_choice=None):
        agent_input = __import__("json").loads(messages[-1]["content"])
        phase = agent_input["public_state"]["phase"]
        tool_calls = []
        if phase == "LEADER_PROPOSAL":
            team = [player["player_id"] for player in agent_input["players"][: agent_input["public_state"]["team_size"]]]
            parsed = {"reasoning_trace": "structured proposal", "speech": "", "confidence": 0.8}
            tool_calls = [{"id": "call_1", "type": "function", "function": {"name": "propose_team", "arguments": __import__("json").dumps({"team": team})}}]
        elif phase == "DISCUSSION":
            parsed = {"reasoning_trace": "structured speech", "speech": "Structured discussion.", "confidence": 0.7}
        elif phase == "VOTE":
            parsed = {"reasoning_trace": "structured vote", "speech": "I approve.", "confidence": 0.7}
            tool_calls = [{"id": "call_2", "type": "function", "function": {"name": "cast_vote", "arguments": __import__("json").dumps({"vote": "approve"})}}]
        elif phase == "QUEST_EXECUTION":
            parsed = {"reasoning_trace": "structured quest", "speech": "", "confidence": 0.7}
            tool_calls = [{"id": "call_3", "type": "function", "function": {"name": "submit_quest_action", "arguments": __import__("json").dumps({"action": "success"})}}]
        else:
            target = next(player["player_id"] for player in agent_input["players"] if player["player_id"] != agent_input["agent_id"])
            parsed = {"reasoning_trace": "structured assassination", "speech": "", "confidence": 0.7}
            tool_calls = [{"id": "call_4", "type": "function", "function": {"name": "choose_assassination_target", "arguments": __import__("json").dumps({"target_player_id": target})}}]
        return {
            "request_json": {"messages": messages, "tools": tools, "tool_choice": tool_choice},
            "response_json": {"choices": [{"message": {"content": parsed, "tool_calls": tool_calls}}]},
            "raw_response_text": __import__("json").dumps(parsed),
            "parsed_output_json": parsed,
            "reasoning_trace": parsed["reasoning_trace"],
            "tool_calls": tool_calls,
            "http_status": 200,
            "duration_ms": 3.5,
            "prompt_tokens": 10,
            "completion_tokens": 15,
            "total_tokens": 25,
            "error_text": "",
        }

    monkeypatch.setattr(OpenAIChatProvider, "complete", fake_complete)
    run = client.post("/api/experiments/runs", json={"requested_games": 3, "player_count": 5, "seed_start": 1, "seed_count": 2}).json()

    assert run["status"] == "completed"
    assert run["summary_json"]["games_completed"] == 3
    assert "top_hotspots" in run["summary_json"]


def test_provider_tool_call_parsing_and_log_fields(client, monkeypatch):
    def fake_complete(self, messages, model_name, tools=None, tool_choice=None):
        parsed = {"reasoning_trace": "vote using tool", "speech": "approve", "confidence": 0.9}
        tool_calls = [{"id": "call_vote", "type": "function", "function": {"name": "cast_vote", "arguments": "{\"vote\":\"approve\"}"}}]
        return {
            "request_json": {"messages": messages, "tools": tools, "tool_choice": tool_choice},
            "response_json": {"choices": [{"message": {"content": parsed, "tool_calls": tool_calls}}]},
            "raw_response_text": "{\"reasoning_trace\":\"vote using tool\"}",
            "parsed_output_json": parsed,
            "reasoning_trace": "vote using tool",
            "tool_calls": tool_calls,
            "http_status": 200,
            "duration_ms": 2.0,
            "prompt_tokens": 1,
            "completion_tokens": 1,
            "total_tokens": 2,
            "error_text": "",
        }

    monkeypatch.setattr(OpenAIChatProvider, "complete", fake_complete)
    room = client.post("/api/rooms", json={"name": "Arena", "host_id": "host_1", "config": {"player_count": 5}}).json()
    fill_room(client, room["id"], 5)
    start = client.post(f"/api/rooms/{room['id']}/start", json={"requested_by": "host_1"}).json()
    game_id = start["game_id"]
    game = client.get(f"/api/games/{game_id}").json()
    team = [player["player_id"] for player in game["players"][: game["required_team_size"]]]
    client.post(f"/api/games/{game_id}/proposal", json={"player_id": "host_1", "team": team})
    client.post(f"/api/games/{game_id}/speech", json={"player_id": "host_1", "speech": "host turn"})
    client.post(f"/api/games/{game_id}/speech", json={"player_id": "p2", "speech": "p2 turn"})
    client.post(f"/api/games/{game_id}/vote", json={"player_id": "host_1", "vote": "approve"})
    client.post(f"/api/games/{game_id}/vote", json={"player_id": "p2", "vote": "approve"})
    all_logs = []
    for agent_id in ["p2", "p3", "p4", "p5"]:
        response = client.get(f"/api/agents/{agent_id}/logs", params={"game_id": game_id}).json()
        all_logs.extend(response["logs"])

    assert all_logs
    tool_logs = [log for log in all_logs if log["tool_name"] == "cast_vote"]
    assert tool_logs
    assert tool_logs[0]["tool_arguments"]["vote"] == "approve"
