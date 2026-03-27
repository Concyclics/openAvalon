from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Float, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import GamePhase, GameStatus, PlayerType, RoomStatus
from app.core.time_utils import utc_now
from app.db.session import Base


class RoomTable(Base):
    __tablename__ = "rooms"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    host_id: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[str] = mapped_column(String, default=RoomStatus.LOBBY.value)
    config_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    players: Mapped[list["RoomPlayerTable"]] = relationship(back_populates="room", cascade="all, delete-orphan")
    games: Mapped[list["GameTable"]] = relationship(back_populates="room", cascade="all, delete-orphan")


class RoomPlayerTable(Base):
    __tablename__ = "room_players"
    __table_args__ = (UniqueConstraint("room_id", "player_id", name="uq_room_player"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    room_id: Mapped[str] = mapped_column(ForeignKey("rooms.id"), index=True)
    player_id: Mapped[str] = mapped_column(String, index=True)
    display_name: Mapped[str] = mapped_column(String, nullable=False)
    seat_index: Mapped[int] = mapped_column(Integer, nullable=False)
    player_type: Mapped[str] = mapped_column(String, default=PlayerType.HUMAN.value)
    ready: Mapped[bool] = mapped_column(Boolean, default=False)
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    room: Mapped["RoomTable"] = relationship(back_populates="players")


class GameTable(Base):
    __tablename__ = "games"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    room_id: Mapped[str] = mapped_column(ForeignKey("rooms.id"), index=True)
    status: Mapped[str] = mapped_column(String, default=GameStatus.CREATED.value)
    round_number: Mapped[int] = mapped_column(Integer, default=1)
    current_leader_seat: Mapped[int] = mapped_column(Integer, default=0)
    current_phase: Mapped[str] = mapped_column(String, default=GamePhase.LOBBY.value)
    quest_success_count: Mapped[int] = mapped_column(Integer, default=0)
    quest_fail_count: Mapped[int] = mapped_column(Integer, default=0)
    discussion_turn_index: Mapped[int] = mapped_column(Integer, default=0)
    rejection_streak: Mapped[int] = mapped_column(Integer, default=0)
    winner: Mapped[str | None] = mapped_column(String, nullable=True)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    room: Mapped["RoomTable"] = relationship(back_populates="games")
    roles: Mapped[list["GameRoleTable"]] = relationship(back_populates="game", cascade="all, delete-orphan")


class GameRoleTable(Base):
    __tablename__ = "game_roles"
    __table_args__ = (UniqueConstraint("game_id", "player_id", name="uq_game_role"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    game_id: Mapped[str] = mapped_column(ForeignKey("games.id"), index=True)
    player_id: Mapped[str] = mapped_column(String, index=True)
    role_name: Mapped[str] = mapped_column(String, nullable=False)
    alignment: Mapped[str] = mapped_column(String, nullable=False)

    game: Mapped["GameTable"] = relationship(back_populates="roles")


class GameEventTable(Base):
    __tablename__ = "game_events"
    __table_args__ = (UniqueConstraint("game_id", "seq", name="uq_game_seq"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    game_id: Mapped[str] = mapped_column(ForeignKey("games.id"), index=True)
    room_id: Mapped[str] = mapped_column(String, index=True)
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    round_number: Mapped[int] = mapped_column(Integer, default=1)
    phase: Mapped[str] = mapped_column(String, nullable=False)
    event_type: Mapped[str] = mapped_column(String, nullable=False)
    payload_json: Mapped[dict] = mapped_column(JSON, default=dict)
    visible_to: Mapped[dict | list | str] = mapped_column(JSON, default="public")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class ProposalTable(Base):
    __tablename__ = "proposals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    game_id: Mapped[str] = mapped_column(ForeignKey("games.id"), index=True)
    round_number: Mapped[int] = mapped_column(Integer, default=1)
    leader_player_id: Mapped[str] = mapped_column(String, nullable=False)
    proposed_team_json: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class VoteTable(Base):
    __tablename__ = "votes"
    __table_args__ = (UniqueConstraint("game_id", "round_number", "player_id", name="uq_vote"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    game_id: Mapped[str] = mapped_column(ForeignKey("games.id"), index=True)
    round_number: Mapped[int] = mapped_column(Integer, default=1)
    player_id: Mapped[str] = mapped_column(String, nullable=False)
    vote_value: Mapped[str] = mapped_column(String, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class QuestActionTable(Base):
    __tablename__ = "quest_actions"
    __table_args__ = (UniqueConstraint("game_id", "round_number", "player_id", name="uq_quest_action"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    game_id: Mapped[str] = mapped_column(ForeignKey("games.id"), index=True)
    round_number: Mapped[int] = mapped_column(Integer, default=1)
    player_id: Mapped[str] = mapped_column(String, nullable=False)
    action_value: Mapped[str] = mapped_column(String, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class AssassinationActionTable(Base):
    __tablename__ = "assassination_actions"
    __table_args__ = (UniqueConstraint("game_id", "assassin_player_id", name="uq_assassin"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    game_id: Mapped[str] = mapped_column(ForeignKey("games.id"), index=True)
    assassin_player_id: Mapped[str] = mapped_column(String, nullable=False)
    target_player_id: Mapped[str] = mapped_column(String, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class AgentProfileTable(Base):
    __tablename__ = "agent_profiles"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    agent_name: Mapped[str] = mapped_column(String, nullable=False)
    avatar_url: Mapped[str | None] = mapped_column(String, nullable=True)
    model_name: Mapped[str] = mapped_column(String, default="heuristic-v1")
    system_prompt: Mapped[str] = mapped_column(Text, default="")
    persona_json: Mapped[dict] = mapped_column(JSON, default=dict)
    voice_config_json: Mapped[dict] = mapped_column(JSON, default=dict)


class MemorySnapshotTable(Base):
    __tablename__ = "memory_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    game_id: Mapped[str] = mapped_column(ForeignKey("games.id"), index=True)
    player_id: Mapped[str] = mapped_column(String, nullable=False)
    round_number: Mapped[int] = mapped_column(Integer, default=1)
    snapshot_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class AgentInvocationTable(Base):
    __tablename__ = "agent_invocations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    game_id: Mapped[str] = mapped_column(String, index=True)
    room_id: Mapped[str] = mapped_column(String, index=True)
    player_id: Mapped[str] = mapped_column(String, index=True)
    round_number: Mapped[int] = mapped_column(Integer, default=1)
    phase: Mapped[str] = mapped_column(String, nullable=False)
    model_name: Mapped[str] = mapped_column(String, nullable=False)
    provider_name: Mapped[str] = mapped_column(String, nullable=False)
    attempt_number: Mapped[int] = mapped_column(Integer, default=1)
    request_json: Mapped[dict] = mapped_column(JSON, default=dict)
    response_json: Mapped[dict] = mapped_column(JSON, default=dict)
    raw_response_text: Mapped[str] = mapped_column(Text, default="")
    parsed_output_json: Mapped[dict] = mapped_column(JSON, default=dict)
    error_text: Mapped[str] = mapped_column(Text, default="")
    http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    duration_ms: Mapped[float] = mapped_column(Float, default=0)
    prompt_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    completion_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reasoning_trace: Mapped[str] = mapped_column(Text, default="")
    fallback_used: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class AgentActionResultTable(Base):
    __tablename__ = "agent_action_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    game_id: Mapped[str] = mapped_column(String, index=True)
    room_id: Mapped[str] = mapped_column(String, index=True)
    player_id: Mapped[str] = mapped_column(String, index=True)
    round_number: Mapped[int] = mapped_column(Integer, default=1)
    phase: Mapped[str] = mapped_column(String, nullable=False)
    invocation_id: Mapped[int | None] = mapped_column(ForeignKey("agent_invocations.id"), nullable=True)
    action_type: Mapped[str] = mapped_column(String, nullable=False)
    action_value_json: Mapped[dict | list | str] = mapped_column(JSON, default=dict)
    speech_text: Mapped[str] = mapped_column(Text, default="")
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    validation_status: Mapped[str] = mapped_column(String, default="accepted")
    fallback_used: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class ExperimentRunTable(Base):
    __tablename__ = "experiment_runs"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    model_name: Mapped[str] = mapped_column(String, nullable=False)
    llm_base_url: Mapped[str] = mapped_column(String, nullable=False)
    requested_games: Mapped[int] = mapped_column(Integer, nullable=False)
    player_count: Mapped[int] = mapped_column(Integer, nullable=False)
    seeds_json: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String, default="created")
    summary_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ExperimentGameSummaryTable(Base):
    __tablename__ = "experiment_game_summaries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("experiment_runs.id"), index=True)
    game_id: Mapped[str] = mapped_column(String, index=True)
    room_id: Mapped[str] = mapped_column(String, index=True)
    seed: Mapped[int] = mapped_column(Integer, nullable=False)
    winner: Mapped[str | None] = mapped_column(String, nullable=True)
    rounds_played: Mapped[int] = mapped_column(Integer, default=0)
    event_count: Mapped[int] = mapped_column(Integer, default=0)
    invocation_count: Mapped[int] = mapped_column(Integer, default=0)
    fallback_count: Mapped[int] = mapped_column(Integer, default=0)
    invalid_action_count: Mapped[int] = mapped_column(Integer, default=0)
    avg_invocation_ms: Mapped[float] = mapped_column(Float, default=0)
    total_game_ms: Mapped[float] = mapped_column(Float, default=0)
    perf_json: Mapped[dict] = mapped_column(JSON, default=dict)
    issue_flags_json: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
