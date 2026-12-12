"""Grounded Ask AI endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Body, Request

from app.api.deps import CurrentSession, DbDep
from app.core.errors import AppError, ErrorCategory
from app.pipeline.ask import answer_question
from app.schemas.ask import AskRequest, AskResult, AskStatus
from app.services.ask import ask_status, prepare_question
from app.services.chats import get_owned_chat

router = APIRouter(tags=["ask ai"])


@router.get("/chats/{chat_id}/ask", response_model=AskStatus)
def get_ask_status(chat_id: str, request: Request, current: CurrentSession, db: DbDep) -> AskStatus:
    chat = get_owned_chat(db, current, chat_id)
    return ask_status(chat, request.app.state.ai_provider is not None)


@router.post("/chats/{chat_id}/ask", response_model=AskResult)
async def post_ask(
    chat_id: str,
    request: Request,
    current: CurrentSession,
    db: DbDep,
    body: Annotated[AskRequest, Body()],
) -> AskResult:
    chat = get_owned_chat(db, current, chat_id)
    provider = request.app.state.ai_provider
    retrieved = prepare_question(db, chat, body, provider is not None)
    if provider is None:  # prepare_question raises; keep the type narrow below.
        raise AppError(
            ErrorCategory.AI_UNAVAILABLE, "AI analysis isn't set up on this server yet.", 503
        )
    return await answer_question(
        db, chat, body.question.strip(), retrieved, provider, request.app.state.settings
    )
