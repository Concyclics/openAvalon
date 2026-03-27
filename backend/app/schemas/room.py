from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from app.core.enums import PlayerType, RoomStatus


class RoomCreateRequest(BaseModel):
    name: str
    host_id: str
    config: dict[str, Any] = Field(default_factory=dict)


class JoinRoomRequest(BaseModel):
    player_id: str
    display_name: str
    player_type: PlayerType = PlayerType.HUMAN
    seat_index: int | None = None


class ReadyRequest(BaseModel):
    player_id: str
    ready: bool = True


class SeatView(BaseModel):
    player_id: str
    display_name: str
    seat_index: int
    player_type: PlayerType
    ready: bool


class RoomViewModel(BaseModel):
    id: str
    name: str
    host_id: str
    status: RoomStatus
    config: dict[str, Any]
    seats: list[SeatView]
    available_actions: list[str]

