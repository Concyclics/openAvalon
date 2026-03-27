from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.game import AssassinationRequest, QuestActionRequest, SpeechRequest, TeamProposalRequest, VoteRequest
from app.services.event_service import EventService
from app.services.game_service import GameService
from app.services.visibility_service import VisibilityService


router = APIRouter(prefix="/api/games", tags=["games"])
visibility_service = VisibilityService()
game_service = GameService(visibility_service, EventService())


@router.get("/{game_id}")
def get_public_game(game_id: str, db: Session = Depends(get_db)):
    return visibility_service.build_public_view(db, game_id)


@router.get("/{game_id}/player/{player_id}")
def get_player_game(game_id: str, player_id: str, db: Session = Depends(get_db)):
    return visibility_service.build_player_view(db, game_id, player_id)


@router.get("/{game_id}/god")
def get_god_view(game_id: str, db: Session = Depends(get_db)):
    return visibility_service.build_god_view(db, game_id)


@router.post("/{game_id}/proposal")
def submit_team_proposal(game_id: str, payload: TeamProposalRequest, db: Session = Depends(get_db)):
    game_service.submit_team_proposal(db, game_id, payload.player_id, payload.team)
    db.commit()
    return visibility_service.build_public_view(db, game_id)


@router.post("/{game_id}/speech")
def submit_speech(game_id: str, payload: SpeechRequest, db: Session = Depends(get_db)):
    game_service.submit_speech(db, game_id, payload.player_id, payload.speech)
    db.commit()
    return visibility_service.build_public_view(db, game_id)


@router.post("/{game_id}/vote")
def submit_vote(game_id: str, payload: VoteRequest, db: Session = Depends(get_db)):
    game_service.submit_vote(db, game_id, payload.player_id, payload.vote)
    db.commit()
    return visibility_service.build_public_view(db, game_id)


@router.post("/{game_id}/quest")
def submit_quest_action(game_id: str, payload: QuestActionRequest, db: Session = Depends(get_db)):
    game_service.submit_quest_action(db, game_id, payload.player_id, payload.action)
    db.commit()
    return visibility_service.build_public_view(db, game_id)


@router.post("/{game_id}/assassination")
def submit_assassination(game_id: str, payload: AssassinationRequest, db: Session = Depends(get_db)):
    game_service.submit_assassination(db, game_id, payload.player_id, payload.target_player_id)
    db.commit()
    return visibility_service.build_public_view(db, game_id)

