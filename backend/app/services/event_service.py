from __future__ import annotations

import time
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.perf import perf_recorder
from app.db.tables import GameEventTable, GameTable
from app.schemas.event import EventEnvelope
from app.ws.event_broker import broker


class EventService:
    def emit(self, db: Session, game: GameTable, event_type: str, payload: dict[str, Any], visibility: Any = "public") -> EventEnvelope:
        with perf_recorder.measure("event.emit"):
            current_seq = db.query(func.max(GameEventTable.seq)).filter(GameEventTable.game_id == game.id).scalar() or 0
            event = GameEventTable(
                game_id=game.id,
                room_id=game.room_id,
                seq=current_seq + 1,
                round_number=game.round_number,
                phase=game.current_phase,
                event_type=event_type,
                payload_json=payload,
                visible_to=visibility,
            )
            db.add(event)
            db.flush()
            envelope = EventEnvelope(
                type=event_type,
                room_id=game.room_id,
                game_id=game.id,
                seq=event.seq,
                timestamp=int(time.time()),
                visibility=visibility,
                payload=payload,
            )
            broker.publish(game.room_id, envelope.model_dump())
            return envelope
