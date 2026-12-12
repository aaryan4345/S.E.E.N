"""Health and session endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app import __version__
from app.api.deps import CurrentSession, SettingsDep, get_database
from app.db.session import Database

router = APIRouter(tags=["system"])


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    version: str
    environment: str
    database: Literal["ok", "unavailable"]
    ai_configured: bool


class SessionResponse(BaseModel):
    active: bool
    created_at: datetime


@router.get("/health", response_model=HealthResponse)
def health(
    settings: SettingsDep, database: Annotated[Database, Depends(get_database)]
) -> JSONResponse:
    db_ok = database.ping()
    body = HealthResponse(
        status="ok" if db_ok else "degraded",
        version=__version__,
        environment=settings.app_env.value,
        database="ok" if db_ok else "unavailable",
        ai_configured=settings.ai_configured,
    )
    return JSONResponse(body.model_dump(), status_code=200 if db_ok else 503)


@router.get("/session", response_model=SessionResponse)
def session_info(current: CurrentSession) -> SessionResponse:
    """Establishes the anonymous session cookie (if missing) and confirms it is active."""
    return SessionResponse(active=True, created_at=current.created_at)
