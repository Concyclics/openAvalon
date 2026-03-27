from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class AgentProfileCreateRequest(BaseModel):
    id: str
    agent_name: str
    model_name: str = "heuristic-v1"
    system_prompt: str = ""
    persona_json: dict[str, Any] = Field(default_factory=dict)
    voice_config_json: dict[str, Any] = Field(default_factory=dict)


class AgentProfileView(BaseModel):
    id: str
    agent_name: str
    model_name: str
    system_prompt: str
    persona_json: dict[str, Any]
    voice_config_json: dict[str, Any]


class AgentInvocationLogView(BaseModel):
    id: int
    game_id: str
    room_id: str
    player_id: str
    round_number: int
    phase: str
    model_name: str
    provider_name: str
    attempt_number: int
    request_json: dict[str, Any]
    response_json: dict[str, Any]
    raw_response_text: str
    parsed_output_json: dict[str, Any]
    error_text: str
    http_status: int | None
    duration_ms: float
    prompt_tokens: int | None
    completion_tokens: int | None
    total_tokens: int | None
    reasoning_trace: str
    fallback_used: bool
    tool_name: str | None = None
    tool_arguments: dict[str, Any] = Field(default_factory=dict)


class AgentLogsResponse(BaseModel):
    agent_id: str
    game_id: str | None = None
    logs: list[AgentInvocationLogView]


class ProviderConfigView(BaseModel):
    base_url: str
    api_style: str
    model_name: str
    timeout_ms: int
    max_retries: int
