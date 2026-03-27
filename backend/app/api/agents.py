from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.db.tables import AgentInvocationTable, AgentProfileTable
from app.schemas.agent import AgentLogsResponse, AgentProfileCreateRequest, AgentProfileView, AgentInvocationLogView, ProviderConfigView


router = APIRouter(prefix="/api/agents", tags=["agents"])


@router.get("", response_model=list[AgentProfileView])
def list_agents(db: Session = Depends(get_db)) -> list[AgentProfileView]:
    rows = db.query(AgentProfileTable).order_by(AgentProfileTable.agent_name.asc()).all()
    return [AgentProfileView.model_validate(row, from_attributes=True) for row in rows]


@router.post("", response_model=AgentProfileView)
def create_agent(payload: AgentProfileCreateRequest, db: Session = Depends(get_db)) -> AgentProfileView:
    row = AgentProfileTable(**payload.model_dump())
    db.merge(row)
    db.commit()
    return AgentProfileView.model_validate(row, from_attributes=True)


@router.get("/provider", response_model=ProviderConfigView)
def get_provider_config() -> ProviderConfigView:
    return ProviderConfigView(
        base_url=settings.llm_base_url,
        api_style=settings.llm_api_style,
        model_name=settings.llm_model,
        timeout_ms=settings.agent_timeout_ms,
        max_retries=settings.agent_max_retries,
    )


@router.get("/{agent_id}/logs", response_model=AgentLogsResponse)
def get_agent_logs(agent_id: str, game_id: str | None = None, db: Session = Depends(get_db)) -> AgentLogsResponse:
    query = db.query(AgentInvocationTable).filter(AgentInvocationTable.player_id == agent_id)
    if game_id:
        query = query.filter(AgentInvocationTable.game_id == game_id)
    rows = query.order_by(AgentInvocationTable.id.desc()).limit(50).all()
    return AgentLogsResponse(
        agent_id=agent_id,
        game_id=game_id,
        logs=[
            AgentInvocationLogView(
                **(
                    AgentInvocationLogView.model_validate(row, from_attributes=True).model_dump()
                    | {
                        "tool_name": (row.parsed_output_json or {}).get("tool_name"),
                        "tool_arguments": (row.parsed_output_json or {}).get("tool_arguments") or {},
                    }
                )
            )
            for row in rows
        ],
    )
