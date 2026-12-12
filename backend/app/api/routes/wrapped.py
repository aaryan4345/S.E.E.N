"""Chat Wrapped and Lore endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Body, Query, Request, Response, status

from app.api.deps import CurrentSession, DbDep
from app.schemas.wrapped import LoreState, WrappedRequest, WrappedState
from app.services.chats import get_owned_chat
from app.services.wrapped import lore_state, start_wrapped, wrapped_state

router = APIRouter(tags=["wrapped and lore"])


@router.get("/chats/{chat_id}/wrapped", response_model=WrappedState)
def get_wrapped(
    chat_id: str,
    request: Request,
    current: CurrentSession,
    db: DbDep,
    year: Annotated[int, Query(ge=2000, le=2100)],
    participant_id: Annotated[str | None, Query(pattern=r"^p\d+$")] = None,
) -> WrappedState:
    return wrapped_state(
        db, get_owned_chat(db, current, chat_id), request.app.state.settings, year, participant_id
    )


@router.post("/chats/{chat_id}/wrapped", response_model=WrappedState)
def post_wrapped(
    chat_id: str,
    request: Request,
    response: Response,
    current: CurrentSession,
    db: DbDep,
    body: Annotated[WrappedRequest, Body()],
) -> WrappedState:
    state, created = start_wrapped(
        db,
        get_owned_chat(db, current, chat_id),
        request.app.state.settings,
        body.year,
        body.participant_id,
        request.app.state.ai_provider is not None,
        body.regenerate,
    )
    if created:
        response.status_code = status.HTTP_202_ACCEPTED
        request.app.state.job_runner.wake()
    return state


@router.get("/chats/{chat_id}/lore", response_model=LoreState)
def get_lore(chat_id: str, request: Request, current: CurrentSession, db: DbDep) -> LoreState:
    return lore_state(db, get_owned_chat(db, current, chat_id), request.app.state.settings)
