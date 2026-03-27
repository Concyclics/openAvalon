from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class EventEnvelope(BaseModel):
    type: str
    room_id: str
    game_id: str
    seq: int
    timestamp: int
    visibility: Any
    payload: dict[str, Any]


class ReplayResponse(BaseModel):
    game_id: str
    events: list[EventEnvelope]

