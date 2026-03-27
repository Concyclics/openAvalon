from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from app.core.enums import GamePhase, GameStatus


class StartGameRequest(BaseModel):
    requested_by: str


class TeamProposalRequest(BaseModel):
    player_id: str
    team: list[str]


class SpeechRequest(BaseModel):
    player_id: str
    speech: str


class VoteRequest(BaseModel):
    player_id: str
    vote: str


class QuestActionRequest(BaseModel):
    player_id: str
    action: str


class AssassinationRequest(BaseModel):
    player_id: str
    target_player_id: str


class PlayerCardView(BaseModel):
    player_id: str
    display_name: str
    seat_index: int
    player_type: str
    is_leader: bool = False
    on_team: bool = False
    vote: str | None = None
    ready: bool = False
    role_hint: str | None = None


class GameStageViewModel(BaseModel):
    game_id: str
    room_id: str
    status: GameStatus
    phase: GamePhase
    round_number: int
    leader_player_id: str | None = None
    required_team_size: int
    quest_score: dict[str, int]
    proposal_team: list[str] = Field(default_factory=list)
    transcript: list[dict[str, Any]] = Field(default_factory=list)
    proposal_history: list[dict[str, Any]] = Field(default_factory=list)
    vote_history: list[dict[str, Any]] = Field(default_factory=list)
    quest_history: list[dict[str, Any]] = Field(default_factory=list)
    players: list[PlayerCardView] = Field(default_factory=list)
    allowed_actions: list[str] = Field(default_factory=list)
    winner: str | None = None


class PlayerPrivateViewModel(BaseModel):
    game: GameStageViewModel
    role: str | None
    alignment: str | None
    private_hints: list[str] = Field(default_factory=list)
    latest_memory: dict[str, Any] = Field(default_factory=dict)


class GodViewModel(BaseModel):
    game: GameStageViewModel
    roles: dict[str, str]
    alignments: dict[str, str]
    suspicion_matrix: list[dict[str, Any]]
    agent_summaries: list[dict[str, Any]]
    timeline: list[dict[str, Any]]
    latest_invocations: list[dict[str, Any]] = Field(default_factory=list)
