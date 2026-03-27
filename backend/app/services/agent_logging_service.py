from __future__ import annotations

from sqlalchemy.orm import Session

from app.db.tables import AgentActionResultTable, AgentInvocationTable


class AgentLoggingService:
    def log_invocation(self, db: Session, payload: dict) -> AgentInvocationTable:
        row = AgentInvocationTable(**payload)
        db.add(row)
        db.flush()
        return row

    def log_action_result(self, db: Session, payload: dict) -> AgentActionResultTable:
        row = AgentActionResultTable(**payload)
        db.add(row)
        db.flush()
        return row
