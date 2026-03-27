from __future__ import annotations

import json
import os
from time import perf_counter

from openai import OpenAI

from app.core.config import settings
from app.core.perf import perf_recorder


class ProviderResponse(dict):
    pass


class OpenAIChatProvider:
    provider_name = "openai_chat"

    def __init__(self) -> None:
        self.client = OpenAI(
            base_url=settings.llm_base_url,
            api_key=os.getenv("OPENAVALON_LLM_API_KEY", "EMPTY"),
            timeout=settings.agent_timeout_ms / 1000,
        )

    def resolve_model_name(self, requested_model: str) -> str:
        if requested_model and requested_model != "default":
            return requested_model
        response = self.client.models.list()
        data = list(getattr(response, "data", []) or [])
        if not data:
            raise ValueError("No models returned by provider")
        first = data[0]
        return getattr(first, "id", None) or first["id"]

    def complete(self, messages: list[dict], model_name: str, tools: list[dict] | None = None, tool_choice: str | dict | None = None) -> ProviderResponse:
        resolved_model = self.resolve_model_name(model_name)
        payload = {
            "model": resolved_model,
            "messages": messages,
            "temperature": 0.2,
            "max_tokens": settings.llm_max_tokens,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = tool_choice or "required"
        else:
            payload["response_format"] = {"type": "json_object"}
        if settings.llm_disable_thinking:
            payload["extra_body"] = {"chat_template_kwargs": {"enable_thinking": False}}
        started = perf_counter()
        with perf_recorder.measure("llm.provider.complete"):
            response = self.client.chat.completions.create(**payload)
        duration_ms = (perf_counter() - started) * 1000
        body = response.model_dump()
        message = (((body.get("choices") or [{}])[0]).get("message") or {})
        raw_content = message.get("content", "")
        parsed = self._parse_content(raw_content)
        tool_calls = self._parse_tool_calls(message.get("tool_calls") or [])
        usage = body.get("usage") or {}
        return ProviderResponse(
            request_json=payload,
            response_json=body,
            raw_response_text=raw_content if isinstance(raw_content, str) else json.dumps(raw_content, ensure_ascii=False),
            parsed_output_json=parsed,
            tool_calls=tool_calls,
            reasoning_trace=parsed.get("reasoning_trace") or body.get("reasoning") or "",
            http_status=200,
            duration_ms=round(duration_ms, 3),
            prompt_tokens=usage.get("prompt_tokens"),
            completion_tokens=usage.get("completion_tokens"),
            total_tokens=usage.get("total_tokens"),
            error_text="",
        )

    def _parse_content(self, raw_content) -> dict:
        if isinstance(raw_content, list):
            raw_content = "".join(
                item.get("text", "") if isinstance(item, dict) else str(item)
                for item in raw_content
            )
        if not raw_content:
            return {}
        if isinstance(raw_content, dict):
            return raw_content
        try:
            return json.loads(raw_content)
        except json.JSONDecodeError:
            return {"speech": raw_content}

    def _parse_tool_calls(self, tool_calls: list[dict]) -> list[dict]:
        normalized = []
        for item in tool_calls:
            function = item.get("function", {}) if isinstance(item, dict) else getattr(item, "function", None)
            if function is None:
                continue
            name = function.get("name") if isinstance(function, dict) else getattr(function, "name", None)
            arguments = function.get("arguments") if isinstance(function, dict) else getattr(function, "arguments", None)
            normalized.append(
                {
                    "id": item.get("id") if isinstance(item, dict) else getattr(item, "id", None),
                    "type": item.get("type", "function") if isinstance(item, dict) else getattr(item, "type", "function"),
                    "function": {"name": name, "arguments": arguments},
                }
            )
        return normalized


def build_messages(
    agent_input: dict,
    system_prompt: str,
    persona_summary: str,
    retry_feedback: str = "",
    tools_enabled: bool = False,
) -> list[dict]:
    phase = agent_input["public_state"]["phase"]
    base = (
        "You are an Avalon agent. Use only visible information. "
        "Always keep reasoning short. Keep speech concise."
    )
    if tools_enabled:
        phase_guidance = (
            "You must call exactly one tool to perform the action for this phase. "
            "Do not describe the action in plain text instead of using a tool. "
            "If you include content, it must be a JSON object with optional keys `reasoning_trace`, `speech`, and `confidence`."
        )
    else:
        phase_guidance = (
            "This is a discussion turn. Do not call any tool. "
            "Return a JSON object with keys `reasoning_trace`, `speech`, and `confidence`."
        )
    prompt_sections = [base, phase_guidance]
    if system_prompt:
        prompt_sections.append(f"Additional system instructions:\n{system_prompt}")
    prompt_sections.append(f"Phase: {phase}")
    prompt_sections.append(f"Persona: {persona_summary}")
    merged_system = "\n\n".join(prompt_sections)
    if retry_feedback:
        merged_system += f"\nPrevious output was invalid: {retry_feedback}. Fix it."
    return [
        {"role": "system", "content": merged_system},
        {"role": "user", "content": json.dumps(agent_input, ensure_ascii=False)},
    ]
