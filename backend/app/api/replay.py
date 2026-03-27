from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.event import ReplayResponse
from app.services.replay_service import ReplayService


router = APIRouter(prefix="/api/games", tags=["replay"])
replay_service = ReplayService()


@router.get("/{game_id}/replay", response_model=ReplayResponse)
def get_replay(game_id: str, db: Session = Depends(get_db)) -> ReplayResponse:
    return replay_service.get_replay(db, game_id)

