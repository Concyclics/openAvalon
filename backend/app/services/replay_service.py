from __future__ import annotations

from sqlalchemy.orm import Session

from app.db.tables import GameEventTable
from app.schemas.event import EventEnvelope, ReplayResponse


class ReplayService:
    def get_replay(self, db: Session, game_id: str) -> ReplayResponse:
        events = db.query(GameEventTable).filter(GameEventTable.game_id == game_id).order_by(GameEventTable.seq.asc()).all()
        room_id = events[0].room_id if events else ""
        return ReplayResponse(
            game_id=game_id,
            events=[
                EventEnvelope(
                    type=event.event_type,
                    room_id=event.room_id,
                    game_id=event.game_id,
                    seq=event.seq,
                    timestamp=int(event.created_at.timestamp()),
                    visibility=event.visible_to,
                    payload=event.payload_json,
                )
                for event in events
            ],
        )

