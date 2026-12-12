"""Group and pair analysis endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Body, Query, Request, Response, status

from app.api.deps import CurrentSession, DbDep
from app.schemas.group import GroupState, PairRequest, PairState
from app.services.chats import get_owned_chat
from app.services.groups import group_state, pair_state, start_group, start_pair

router = APIRouter(tags=["group analysis"])


@router.get("/chats/{chat_id}/group", response_model=GroupState)
def get_group(chat_id: str, request: Request, current: CurrentSession, db: DbDep) -> GroupState:
    chat = get_owned_chat(db, current, chat_id)
    return group_state(
        db, chat, request.app.state.settings, request.app.state.ai_provider is not None
    )


@router.post("/chats/{chat_id}/group", response_model=GroupState)
def post_group(
    chat_id: str, request: Request, response: Response, current: CurrentSession, db: DbDep
) -> GroupState:
    chat = get_owned_chat(db, current, chat_id)
    state, created = start_group(
        db, chat, request.app.state.settings, request.app.state.ai_provider is not None
    )
    if created:
        response.status_code = status.HTTP_202_ACCEPTED
        request.app.state.job_runner.wake()
    return state


@router.get("/chats/{chat_id}/pairs", response_model=PairState)
def get_pair(
    chat_id: str,
    request: Request,
    current: CurrentSession,
    db: DbDep,
    participant_a: Annotated[str, Query(pattern=r"^p\d+$")],
    participant_b: Annotated[str, Query(pattern=r"^p\d+$")],
) -> PairState:
    chat = get_owned_chat(db, current, chat_id)
    return pair_state(db, chat, request.app.state.settings, participant_a, participant_b)


@router.post("/chats/{chat_id}/pairs", response_model=PairState)
def post_pair(
    chat_id: str,
    request: Request,
    response: Response,
    current: CurrentSession,
    db: DbDep,
    body: Annotated[PairRequest, Body()],
) -> PairState:
    chat = get_owned_chat(db, current, chat_id)
    state, created = start_pair(
        db,
        chat,
        request.app.state.settings,
        request.app.state.ai_provider is not None,
        body.participant_a,
        body.participant_b,
    )
    if created:
        response.status_code = status.HTTP_202_ACCEPTED
        request.app.state.job_runner.wake()
    return state
