"""Fictional group universe endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Body, Query, Request, Response, status

from app.api.deps import CurrentSession, DbDep
from app.pipeline.universe_schema import UniverseConfig, UniverseKind, UniverseTone
from app.schemas.universe import UniverseRequest, UniverseState
from app.services.chats import get_owned_chat
from app.services.universes import start_universe, universe_state

router = APIRouter(tags=["fictional universe"])


def _config(kind: UniverseKind, tone: UniverseTone, custom_name: str) -> UniverseConfig:
    return UniverseConfig(kind=kind, tone=tone, custom_name=custom_name)


@router.get("/chats/{chat_id}/universe", response_model=UniverseState)
def get_universe(
    chat_id: str,
    request: Request,
    current: CurrentSession,
    db: DbDep,
    kind: Annotated[UniverseKind, Query()] = "anime",
    tone: Annotated[UniverseTone, Query()] = "balanced",
    custom_name: Annotated[str, Query(max_length=60)] = "",
) -> UniverseState:
    chat = get_owned_chat(db, current, chat_id)
    config = _config(kind, tone, custom_name)
    return universe_state(
        db, chat, request.app.state.settings, config, request.app.state.ai_provider is not None
    )


@router.post("/chats/{chat_id}/universe", response_model=UniverseState)
def post_universe(
    chat_id: str,
    request: Request,
    response: Response,
    current: CurrentSession,
    db: DbDep,
    body: Annotated[UniverseRequest, Body()],
) -> UniverseState:
    chat = get_owned_chat(db, current, chat_id)
    state, created = start_universe(
        db,
        chat,
        request.app.state.settings,
        body.config,
        request.app.state.ai_provider is not None,
    )
    if created:
        response.status_code = status.HTTP_202_ACCEPTED
        request.app.state.job_runner.wake()
    return state
