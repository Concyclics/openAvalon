from __future__ import annotations

from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.enums import PlayerType, RoomStatus
from app.db.tables import RoomPlayerTable, RoomTable
from app.schemas.room import JoinRoomRequest, ReadyRequest, RoomCreateRequest


class RoomService:
    def create_room(self, db: Session, payload: RoomCreateRequest) -> RoomTable:
        room = RoomTable(
            id=f"room_{uuid4().hex[:8]}",
            name=payload.name,
            host_id=payload.host_id,
            status=RoomStatus.LOBBY.value,
            config_json={
                "player_count": payload.config.get("player_count", 5),
                "allow_spectators": payload.config.get("allow_spectators", True),
                "god_mode": payload.config.get("god_mode", True),
                "voice_enabled": payload.config.get("voice_enabled", False),
                "random_seed": payload.config.get("random_seed"),
            },
        )
        db.add(room)
        db.flush()
        host_join = JoinRoomRequest(
            player_id=payload.host_id,
            display_name=payload.host_id,
            player_type=PlayerType.HUMAN,
            seat_index=0,
        )
        self.join_room(db, room.id, host_join)
        return room

    def join_room(self, db: Session, room_id: str, payload: JoinRoomRequest) -> RoomPlayerTable:
        room = db.query(RoomTable).filter(RoomTable.id == room_id).one_or_none()
        if not room:
            raise HTTPException(status_code=404, detail="Room not found")
        existing = (
            db.query(RoomPlayerTable)
            .filter(RoomPlayerTable.room_id == room_id, RoomPlayerTable.player_id == payload.player_id)
            .one_or_none()
        )
        if existing:
            return existing

        occupied = {player.seat_index for player in room.players}
        seat_index = payload.seat_index
        if seat_index is None:
            for idx in range(room.config_json["player_count"]):
                if idx not in occupied:
                    seat_index = idx
                    break
        if seat_index is None or seat_index in occupied:
            raise HTTPException(status_code=400, detail="Seat unavailable")

        player = RoomPlayerTable(
            room_id=room_id,
            player_id=payload.player_id,
            display_name=payload.display_name,
            player_type=payload.player_type.value,
            seat_index=seat_index,
            ready=False,
        )
        db.add(player)
        db.flush()
        return player

    def set_ready(self, db: Session, room_id: str, payload: ReadyRequest) -> RoomPlayerTable:
        player = (
            db.query(RoomPlayerTable)
            .filter(RoomPlayerTable.room_id == room_id, RoomPlayerTable.player_id == payload.player_id)
            .one_or_none()
        )
        if not player:
            raise HTTPException(status_code=404, detail="Player not found")
        player.ready = payload.ready
        db.flush()
        return player
