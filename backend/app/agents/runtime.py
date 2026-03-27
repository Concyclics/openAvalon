from __future__ import annotations

from time import perf_counter

import httpx
from openai import APIConnectionError, APIError, APITimeoutError, BadRequestError
from sqlalchemy.orm import Session

from app.agents.memory import build_initial_memory, update_memory_with_votes
from app.agents.policy import heuristic_decision
from app.agents.prompting import summarize_persona
from app.agents.provider import OpenAIChatProvider, build_messages
from app.agents.tools import build_action_tools, extract_tool_name_and_arguments, map_tool_call_to_action, validate_agent_action
from app.core.config import settings
from app.core.perf import perf_recorder
from app.db.tables import AgentProfileTable, MemorySnapshotTable
from app.services.agent_logging_service import AgentLoggingService
from app.services.visibility_service import VisibilityService


class AgentRuntimeService:
    def __init__(self, visibility_service: VisibilityService):
        self.visibility_service = visibility_service
        self.provider = OpenAIChatProvider()
        self.logging_service = AgentLoggingService()

    def ensure_profile(self, db: Session, player_id: str) -> AgentProfileTable | None:
        return db.query(AgentProfileTable).filter(AgentProfileTable.id == player_id).one_or_none()

    def build_agent_input(self, db: Session, game_id: str, player_id: str) -> dict:
        with perf_recorder.measure("agent.build_input"):
            player_view = self.visibility_service.build_agent_view(db, game_id, player_id)
            game = player_view.game
            latest = (
                db.query(MemorySnapshotTable)
                .filter(MemorySnapshotTable.game_id == game_id, MemorySnapshotTable.player_id == player_id)
                .order_by(MemorySnapshotTable.id.desc())
                .first()
            )
            memory = latest.snapshot_json if latest else build_initial_memory([card.player_id for card in game.players], player_id)
            memory = update_memory_with_votes(memory, game.vote_history, player_id)
            return {
                "agent_id": player_id,
                "role": player_view.role,
                "persona": self.ensure_profile(db, player_id).persona_json if self.ensure_profile(db, player_id) else {},
                "public_state": {
                    "round": game.round_number,
                    "phase": game.phase.value,
                    "leader": game.leader_player_id,
                    "proposal_team": game.proposal_team,
                    "quest_history": game.quest_history,
                    "vote_history": game.vote_history,
                    "team_size": game.required_team_size,
                },
                "private_state": {"role_hints": player_view.private_hints},
                "memory": memory,
                "allowed_actions": game.allowed_actions,
                "players": [card.model_dump() for card in game.players],
                "room_id": game.room_id,
            }

    def decide(self, db: Session, game_id: str, player_id: str) -> dict:
        started = perf_counter()
        agent_input = self.build_agent_input(db, game_id, player_id)
        profile = self.ensure_profile(db, player_id)
        model_name = profile.model_name if profile and profile.model_name != "heuristic-v1" else "default"
        system_prompt = profile.system_prompt if profile else ""
        persona_summary = summarize_persona(profile.persona_json if profile else {})
        invocation = None
        parsed_output = {}
        error_text = ""
        retry_feedback = ""
        fallback_used = False
        reasoning_trace = ""
        speech = ""
        confidence = None
        tool_name = None
        tool_arguments = {}
        action = {"type": "noop", "value": None}
        tools_enabled = "speak" not in set(agent_input["allowed_actions"])

        max_attempts = max(1, settings.agent_max_retries + 1)
        for attempt in range(1, max_attempts + 1):
            try:
                tools = build_action_tools(agent_input) if tools_enabled else None
                messages = build_messages(
                    agent_input,
                    system_prompt,
                    persona_summary,
                    retry_feedback=retry_feedback,
                    tools_enabled=tools_enabled,
                )
                response = self.provider.complete(messages, model_name, tools=tools, tool_choice="required" if tools else None)
                parsed_output = response.get("parsed_output_json", {})
                reasoning_trace = parsed_output.get("reasoning_trace") or response.get("reasoning_trace", "")
                speech = parsed_output.get("speech", "")
                confidence = parsed_output.get("confidence")

                if tools_enabled:
                    tool_name, tool_arguments = extract_tool_name_and_arguments(response.get("tool_calls", []))
                    action = map_tool_call_to_action(tool_name, tool_arguments)
                else:
                    action = {"type": "speak", "value": speech}
                    tool_name, tool_arguments = None, {}

                validation_status = "accepted" if validate_agent_action(action, agent_input["allowed_actions"], agent_input) else "invalid_action"
                parsed_snapshot = {
                    **parsed_output,
                    "action": action,
                    "tool_name": tool_name,
                    "tool_arguments": tool_arguments,
                }
                invocation = self.logging_service.log_invocation(
                    db,
                    {
                        "game_id": game_id,
                        "room_id": agent_input["room_id"],
                        "player_id": player_id,
                        "round_number": agent_input["public_state"]["round"],
                        "phase": agent_input["public_state"]["phase"],
                        "model_name": model_name,
                        "provider_name": self.provider.provider_name,
                        "attempt_number": attempt,
                        "request_json": response["request_json"],
                        "response_json": response["response_json"],
                        "raw_response_text": response["raw_response_text"],
                        "parsed_output_json": parsed_snapshot,
                        "error_text": response.get("error_text", ""),
                        "http_status": response.get("http_status"),
                        "duration_ms": response.get("duration_ms", 0),
                        "prompt_tokens": response.get("prompt_tokens"),
                        "completion_tokens": response.get("completion_tokens"),
                        "total_tokens": response.get("total_tokens"),
                        "reasoning_trace": reasoning_trace,
                        "fallback_used": False,
                    },
                )
                if validation_status == "accepted":
                    break
                error_text = "invalid_tool_call"
                retry_feedback = f"tool_name={tool_name} tool_arguments={tool_arguments} allowed_actions={agent_input['allowed_actions']}"
            except (httpx.HTTPError, ValueError, KeyError, APIError, APIConnectionError, APITimeoutError, BadRequestError) as exc:
                error_text = str(exc)
                retry_feedback = error_text
                invocation = self.logging_service.log_invocation(
                    db,
                    {
                        "game_id": game_id,
                        "room_id": agent_input["room_id"],
                        "player_id": player_id,
                        "round_number": agent_input["public_state"]["round"],
                        "phase": agent_input["public_state"]["phase"],
                        "model_name": model_name,
                        "provider_name": self.provider.provider_name,
                        "attempt_number": attempt,
                        "request_json": {"agent_input": agent_input, "retry_feedback": retry_feedback},
                        "response_json": {},
                        "raw_response_text": "",
                        "parsed_output_json": {"tool_name": tool_name, "tool_arguments": tool_arguments},
                        "error_text": str(exc),
                        "http_status": None,
                        "duration_ms": 0,
                        "prompt_tokens": None,
                        "completion_tokens": None,
                        "total_tokens": None,
                        "reasoning_trace": "",
                        "fallback_used": False,
                    },
                )

        if not validate_agent_action(action, agent_input["allowed_actions"], agent_input):
            fallback_used = True
            fallback = heuristic_decision(agent_input)
            action = fallback["action"]
            speech = fallback["speech"]
            confidence = fallback["confidence"]
            reasoning_trace = fallback["reasoning_trace"]
            if invocation:
                invocation.fallback_used = True
                invocation.parsed_output_json = {
                    **(invocation.parsed_output_json or {}),
                    "tool_name": tool_name,
                    "tool_arguments": tool_arguments,
                    "fallback_action": action,
                }

        suspicion = agent_input["memory"].get("suspicion", {})
        total_duration_ms = round((perf_counter() - started) * 1000, 3)
        perf_recorder.record("agent.decide.total", total_duration_ms)
        db.add(
            MemorySnapshotTable(
                game_id=game_id,
                player_id=player_id,
                round_number=agent_input["public_state"]["round"],
                snapshot_json={
                    "belief_update": suspicion,
                    "reasoning_summary": reasoning_trace[:400],
                    "latency_ms": total_duration_ms,
                    "fallback_used": fallback_used,
                    "tool_name": tool_name,
                    "tool_arguments": tool_arguments,
                },
            )
        )
        db.flush()
        self.logging_service.log_action_result(
            db,
            {
                "game_id": game_id,
                "room_id": agent_input["room_id"],
                "player_id": player_id,
                "round_number": agent_input["public_state"]["round"],
                "phase": agent_input["public_state"]["phase"],
                "invocation_id": invocation.id if invocation else None,
                "action_type": action["type"],
                "action_value_json": {"value": action.get("value"), "tool_name": tool_name, "tool_arguments": tool_arguments},
                "speech_text": speech,
                "confidence": confidence,
                "validation_status": "fallback" if fallback_used else ("error" if error_text else "accepted"),
                "fallback_used": fallback_used,
            },
        )
        return {
            "reasoning_summary": reasoning_trace[:400] or f"{agent_input['role']} selected {action['type']}.",
            "reasoning_trace": reasoning_trace,
            "belief_update": suspicion,
            "action": action,
            "speech": speech,
            "confidence": confidence,
            "fallback_used": fallback_used,
            "error_text": error_text,
            "tool_name": tool_name,
            "tool_arguments": tool_arguments,
        }
