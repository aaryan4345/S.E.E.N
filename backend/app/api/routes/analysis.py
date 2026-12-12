"""Statistics, stage-1 analysis and job status. Thin handlers; logic lives in services."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Body, Request, Response, status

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
from app.services.analytics import get_or_compute_analytics
from app.services.chats import get_owned_chat

router = APIRouter(tags=["analysis"])


def _config(request: Request) -> IntelligenceConfig:
    return IntelligenceConfig.from_settings(request.app.state.settings)


def _ai_available(request: Request) -> bool:
    return request.app.state.ai_provider is not None


@router.get("/chats/{chat_id}/stats", response_model=ChatAnalytics)
def chat_stats(chat_id: str, current: CurrentSession, db: DbDep) -> ChatAnalytics:
    return get_or_compute_analytics(db, get_owned_chat(db, current, chat_id))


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
