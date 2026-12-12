"""Session-protected routes for fictional universe artwork."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Body, Query, Request, Response, status

from app.api.deps import CurrentSession, DbDep
from app.pipeline.universe_schema import UniverseConfig, UniverseKind, UniverseTone
from app.schemas.visuals import VisualRequest, VisualState
from app.services.chats import get_owned_chat
from app.services.visuals import get_image_response, start_visual, visual_state

router = APIRouter(tags=["universe visuals"])


def _config(kind: UniverseKind, tone: UniverseTone, custom_name: str) -> UniverseConfig:
    return UniverseConfig(kind=kind, tone=tone, custom_name=custom_name)


@router.get("/chats/{chat_id}/visuals", response_model=VisualState)
def get_visual(
    chat_id: str,
    subject: Annotated[str, Query(pattern=r"^(poster|p[1-9][0-9]*)$")],
    request: Request,
    current: CurrentSession,
    db: DbDep,
    kind: Annotated[UniverseKind, Query()] = "anime",
    tone: Annotated[UniverseTone, Query()] = "balanced",
    custom_name: Annotated[str, Query(max_length=60)] = "",
) -> VisualState:
    chat = get_owned_chat(db, current, chat_id)
    return visual_state(
        db,
        chat,
        request.app.state.settings,
        _config(kind, tone, custom_name),
        subject,
        request.app.state.ai_provider is not None,
    )


@router.post("/chats/{chat_id}/visuals", response_model=VisualState)
def post_visual(
    chat_id: str,
    request: Request,
    response: Response,
    current: CurrentSession,
    db: DbDep,
    body: Annotated[VisualRequest, Body()],
) -> VisualState:
    chat = get_owned_chat(db, current, chat_id)
    state, created = start_visual(
        db,
        chat,
        request.app.state.settings,
        body.config,
        body.subject,
        request.app.state.ai_provider is not None,
    )
    if created:
        response.status_code = status.HTTP_202_ACCEPTED
        request.app.state.job_runner.wake()
    return state


@router.get("/chats/{chat_id}/images/{image_id}")
def get_image(
    chat_id: str, image_id: str, current: CurrentSession, db: DbDep, request: Request
) -> Response:
    chat = get_owned_chat(db, current, chat_id)
    return get_image_response(db, chat, request.app.state.settings, image_id)
