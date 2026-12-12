"""Shared FastAPI dependencies."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request, Response
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.models import BrowserSession
from app.db.session import Database
from app.services.sessions import resolve_session


def get_settings_dep(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


def get_database(request: Request) -> Database:
    database: Database = request.app.state.db
    return database


def get_db(database: Annotated[Database, Depends(get_database)]) -> Iterator[Session]:
    yield from database.session()


SettingsDep = Annotated[Settings, Depends(get_settings_dep)]
DbDep = Annotated[Session, Depends(get_db)]


def get_current_session(
    request: Request, response: Response, db: DbDep, settings: SettingsDep
) -> BrowserSession:
    """Resolve (or create) the caller's anonymous session and set the cookie when new."""
    presented = request.cookies.get(settings.session_cookie_name)
    resolved = resolve_session(db, presented)
    if resolved.new_token is not None:
        response.set_cookie(
            key=settings.session_cookie_name,
            value=resolved.new_token,
            max_age=settings.session_max_age_days * 86400,
            httponly=True,
            secure=bool(settings.session_cookie_secure),
            samesite="lax",
            path="/",
        )
    return resolved.record


CurrentSession = Annotated[BrowserSession, Depends(get_current_session)]
