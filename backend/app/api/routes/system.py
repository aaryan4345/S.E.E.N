"""Health and session endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Response, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app import __version__
from app.api.deps import CurrentSession, DbDep, SettingsDep, get_database
from app.db.session import Database
from app.services.chats import delete_session_data

router = APIRouter(tags=["system"])


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    version: str
    environment: str
    database: Literal["ok", "unavailable"]
    ai_configured: bool


class PublicConfig(BaseModel):
    max_upload_mb: int
    data_retention_days: int
    ai_configured: bool
    ai_tier: str  # "free" | "paid": decides the data-use wording shown before AI analysis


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


@router.get("/config", response_model=PublicConfig)
def public_config(settings: SettingsDep) -> PublicConfig:
    """Non-secret limits the UI needs to describe uploads honestly."""
    return PublicConfig(
        max_upload_mb=settings.max_upload_mb,
        data_retention_days=settings.data_retention_days,
        ai_configured=settings.ai_configured,
        ai_tier=settings.gemini_tier.value,
    )


@router.get("/session", response_model=SessionResponse)
def session_info(current: CurrentSession) -> SessionResponse:
    """Establishes the anonymous session cookie (if missing) and confirms it is active."""
    return SessionResponse(active=True, created_at=current.created_at)


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_my_data(current: CurrentSession, db: DbDep, settings: SettingsDep) -> Response:
    """Delete this browser's session and every chat and derived result it owns."""
    delete_session_data(db, current, settings.data_dir)
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    response.delete_cookie(
        settings.session_cookie_name,
        path="/",
        httponly=True,
        secure=bool(settings.session_cookie_secure),
        samesite="lax",
    )
    return response
