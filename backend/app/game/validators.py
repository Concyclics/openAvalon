from __future__ import annotations

from fastapi import HTTPException

from app.core.enums import GamePhase


def require_phase(current_phase: str, expected: GamePhase) -> None:
    if current_phase != expected.value:
        raise HTTPException(status_code=400, detail=f"Action only allowed in {expected.value}, got {current_phase}")


def require(condition: bool, detail: str) -> None:
    if not condition:
        raise HTTPException(status_code=400, detail=detail)

