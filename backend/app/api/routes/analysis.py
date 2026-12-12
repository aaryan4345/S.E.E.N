"""Statistics, stage-1 analysis and job status. Thin handlers; logic lives in services."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Body, Request, Response, status
from fastapi.responses import JSONResponse

from app.analytics.models import ChatAnalytics
from app.api.deps import CurrentSession, DbDep
from app.pipeline.intelligence import IntelligenceConfig
from app.schemas.analysis import AnalyseRequest, IntelligenceState, JobOut
from app.services.analysis import (
    get_owned_job,
    intelligence_state,
    job_out,
    start_intelligence,
)
from app.services.analytics import (
    cached_analytics,
    get_or_compute_analytics,
    is_computing,
    precompute_analytics,
)
from app.services.chats import get_owned_chat

router = APIRouter(tags=["analysis"])


def _config(request: Request) -> IntelligenceConfig:
    return IntelligenceConfig.from_settings(request.app.state.settings)


def _ai_available(request: Request) -> bool:
    return request.app.state.ai_provider is not None


# Chats up to this size are measured inline (well under a second); larger ones in the background.
INLINE_STATS_MAX_MESSAGES = 20_000


@router.get(
    "/chats/{chat_id}/stats",
    response_model=ChatAnalytics,
    responses={202: {"description": "Statistics are still being computed; poll again."}},
)
def chat_stats(
    chat_id: str,
    request: Request,
    background: BackgroundTasks,
    current: CurrentSession,
    db: DbDep,
) -> ChatAnalytics | JSONResponse:
    chat = get_owned_chat(db, current, chat_id)
    cached = cached_analytics(db, chat)
    if cached is not None:
        return cached
    if chat.message_count <= INLINE_STATS_MAX_MESSAGES and not is_computing(chat.id):
        return get_or_compute_analytics(db, chat)
    if not is_computing(chat.id):
        background.add_task(precompute_analytics, request.app.state.db, chat.id)
    return JSONResponse(
        status_code=status.HTTP_202_ACCEPTED,
        content={"status": "computing", "message_count": chat.message_count},
    )


@router.get("/chats/{chat_id}/intelligence", response_model=IntelligenceState)
def get_intelligence(
    chat_id: str, request: Request, current: CurrentSession, db: DbDep
) -> IntelligenceState:
    chat = get_owned_chat(db, current, chat_id)
    return intelligence_state(db, chat, _config(request), _ai_available(request))


@router.post("/chats/{chat_id}/intelligence", response_model=IntelligenceState)
def post_intelligence(
    chat_id: str,
    request: Request,
    response: Response,
    current: CurrentSession,
    db: DbDep,
    body: Annotated[AnalyseRequest, Body()] = AnalyseRequest(),  # noqa: B008
) -> IntelligenceState:
    chat = get_owned_chat(db, current, chat_id)
    state, created = start_intelligence(
        db, chat, body.consent, _config(request), _ai_available(request)
    )
    if created:
        response.status_code = status.HTTP_202_ACCEPTED
        request.app.state.job_runner.wake()
    return state


@router.get("/jobs/{job_id}", response_model=JobOut)
def get_job(job_id: str, current: CurrentSession, db: DbDep) -> JobOut:
    return job_out(get_owned_job(db, current, job_id))
