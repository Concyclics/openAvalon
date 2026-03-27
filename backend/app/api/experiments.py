from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.db.tables import ExperimentGameSummaryTable, ExperimentRunTable
from app.schemas.experiment import ExperimentRunRequest, ExperimentRunView, ExperimentGameSummaryView
from app.services.experiment_service import ExperimentService


router = APIRouter(prefix="/api/experiments", tags=["experiments"])
experiment_service = ExperimentService()


@router.post("/runs", response_model=ExperimentRunView)
def create_experiment_run(payload: ExperimentRunRequest, db: Session = Depends(get_db)) -> ExperimentRunView:
    run = experiment_service.create_run(db, payload)
    db.commit()
    game_rows = db.query(ExperimentGameSummaryTable).filter(ExperimentGameSummaryTable.run_id == run.id).all()
    return ExperimentRunView(
        **{
            "id": run.id,
            "model_name": run.model_name,
            "llm_base_url": run.llm_base_url,
            "requested_games": run.requested_games,
            "player_count": run.player_count,
            "seeds_json": run.seeds_json,
            "status": run.status,
            "summary_json": run.summary_json,
            "game_summaries": [ExperimentGameSummaryView.model_validate(row, from_attributes=True) for row in game_rows],
        }
    )


@router.get("/{run_id}", response_model=ExperimentRunView)
def get_experiment_run(run_id: str, db: Session = Depends(get_db)) -> ExperimentRunView:
    run = db.query(ExperimentRunTable).filter(ExperimentRunTable.id == run_id).one()
    game_rows = db.query(ExperimentGameSummaryTable).filter(ExperimentGameSummaryTable.run_id == run.id).all()
    return ExperimentRunView(
        **{
            "id": run.id,
            "model_name": run.model_name,
            "llm_base_url": run.llm_base_url,
            "requested_games": run.requested_games,
            "player_count": run.player_count,
            "seeds_json": run.seeds_json,
            "status": run.status,
            "summary_json": run.summary_json,
            "game_summaries": [ExperimentGameSummaryView.model_validate(row, from_attributes=True) for row in game_rows],
        }
    )
