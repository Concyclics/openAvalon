from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ExperimentRunRequest(BaseModel):
    requested_games: int = 100
    player_count: int = 5
    seed_start: int = 1
    seed_count: int = 3
    players_per_seed: int | None = None


class ExperimentGameSummaryView(BaseModel):
    game_id: str
    room_id: str
    seed: int
    winner: str | None
    rounds_played: int
    event_count: int
    invocation_count: int
    fallback_count: int
    invalid_action_count: int
    avg_invocation_ms: float
    total_game_ms: float
    perf_json: dict[str, Any]
    issue_flags_json: list[str]


class ExperimentRunView(BaseModel):
    id: str
    model_name: str
    llm_base_url: str
    requested_games: int
    player_count: int
    seeds_json: list[int]
    status: str
    summary_json: dict[str, Any]
    game_summaries: list[ExperimentGameSummaryView] = Field(default_factory=list)
