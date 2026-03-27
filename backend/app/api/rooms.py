from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.game import StartGameRequest
from app.schemas.room import JoinRoomRequest, ReadyRequest, RoomCreateRequest, RoomViewModel
from app.services.event_service import EventService
from app.services.game_service import GameService
from app.services.room_service import RoomService
from app.services.visibility_service import VisibilityService


router = APIRouter(prefix="/api/rooms", tags=["rooms"])
room_service = RoomService()
visibility_service = VisibilityService()
game_service = GameService(visibility_service, EventService())


@router.post("", response_model=RoomViewModel)
def create_room(payload: RoomCreateRequest, db: Session = Depends(get_db)) -> RoomViewModel:
    room = room_service.create_room(db, payload)
    db.commit()
    return visibility_service.build_room_view(db, room.id)


@router.post("/{room_id}/join", response_model=RoomViewModel)
def join_room(room_id: str, payload: JoinRoomRequest, db: Session = Depends(get_db)) -> RoomViewModel:
    room_service.join_room(db, room_id, payload)
    db.commit()
    return visibility_service.build_room_view(db, room_id)


@router.post("/{room_id}/ready", response_model=RoomViewModel)
def set_ready(room_id: str, payload: ReadyRequest, db: Session = Depends(get_db)) -> RoomViewModel:
    room_service.set_ready(db, room_id, payload)
    db.commit()
    return visibility_service.build_room_view(db, room_id)


@router.post("/{room_id}/start")
def start_game(room_id: str, payload: StartGameRequest, db: Session = Depends(get_db)) -> dict:
    game = game_service.start_game(db, room_id, payload.requested_by)
    db.commit()
    return {"room_id": room_id, "game_id": game.id}


@router.get("/{room_id}", response_model=RoomViewModel)
def get_room(room_id: str, db: Session = Depends(get_db)) -> RoomViewModel:
    return visibility_service.build_room_view(db, room_id)

