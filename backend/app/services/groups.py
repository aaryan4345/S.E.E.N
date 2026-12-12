"""Group and pair analysis state, evidence retrieval, and job creation."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal, cast

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AppError, ErrorCategory
from app.db.models import Chat, Job, Participant
from app.jobs.runner import QUEUED
from app.pipeline import intelligence
from app.pipeline.group import GROUP_JOB, PAIR_JOB, group_key, pair_key
from app.pipeline.group_schema import GroupAnalysis, PairAnalysis, cited_ids
from app.schemas.analysis import EvidenceMessage
from app.schemas.group import GroupResult, GroupState, PairResult, PairState
from app.services.analysis import AI_CONSENT_REQUIRED, job_out
from app.services.artifacts import find_artifact
from app.services.chat_data import messages_by_ids

Status = Literal["not_started", "queued", "running", "failed", "ready"]


def _map_ready(session: Session, chat: Chat, settings: Settings) -> bool:
    return (
        find_artifact(
            session,
            chat.id,
            intelligence.final_key(intelligence.IntelligenceConfig.from_settings(settings)),
        )
        is not None
    )


def _evidence(session: Session, chat_id: str, ids: list[str]) -> dict[str, EvidenceMessage]:
    people = session.scalars(select(Participant).where(Participant.chat_id == chat_id)).all()
    local = {p.id: p.local_id for p in people}
    return {
        f"m{m.ordinal}": EvidenceMessage(
            id=f"m{m.ordinal}",
            participant_id=local.get(m.participant_id) if m.participant_id else None,
            sent_at=m.sent_at,
            kind=m.kind,
            text=m.text,
        )
        for m in messages_by_ids(session, chat_id, ids)
    }


def _latest_job(
    session: Session,
    chat_id: str,
    kind: str,
    params: Mapping[str, object] | None = None,
) -> Job | None:
    rows = session.scalars(
        select(Job).where(Job.chat_id == chat_id, Job.kind == kind).order_by(Job.created_at.desc())
    )
    for row in rows:
        if params is None or all(row.params.get(k) == v for k, v in params.items()):
            return row
    return None


def group_state(session: Session, chat: Chat, settings: Settings, ai_available: bool) -> GroupState:
    artifact = find_artifact(session, chat.id, group_key(settings.gemini_text_model))
    job = _latest_job(session, chat.id, GROUP_JOB)
    status: Status = (
        "ready"
        if artifact
        else (
            "queued"
            if job and job.status == "queued"
            else "running"
            if job and job.status == "running"
            else "failed"
            if job and job.status == "failed"
            else "not_started"
        )
    )
    result = None
    if artifact:
        raw = artifact.data
        data = GroupAnalysis.model_validate(raw["result"])
        result = GroupResult(
            artifact_id=artifact.id,
            created_at=artifact.created_at,
            data=data,
            reply_stats=cast(list[dict[str, int | str]], raw["reply_stats"]),
            evidence=_evidence(session, chat.id, cited_ids(data)),
        )
    return GroupState(
        status=status,
        ai_available=ai_available,
        map_ready=_map_ready(session, chat, settings),
        job=job_out(job) if job else None,
        result=result,
    )


def start_group(
    session: Session, chat: Chat, settings: Settings, ai_available: bool
) -> tuple[GroupState, bool]:
    if chat.chat_type != "group":
        raise AppError(
            ErrorCategory.VALIDATION,
            "Group analysis is only available for group chats.",
            status_code=422,
        )
    if not ai_available:
        raise AppError(
            ErrorCategory.AI_UNAVAILABLE, "AI analysis isn't set up on this server yet.", 503
        )
    if chat.ai_consent_at is None:
        raise AppError(ErrorCategory.CONSENT_REQUIRED, AI_CONSENT_REQUIRED, status_code=400)
    if not _map_ready(session, chat, settings):
        raise AppError(
            ErrorCategory.MAP_REQUIRED, "Build the conversation map first.", status_code=409
        )
    state = group_state(session, chat, settings, ai_available)
    if state.status in ("ready", "queued", "running"):
        return state, False
    session.add(Job(chat_id=chat.id, kind=GROUP_JOB, status=QUEUED, params={}))
    session.commit()
    return group_state(session, chat, settings, ai_available), True


def pair_state(session: Session, chat: Chat, settings: Settings, a: str, b: str) -> PairState:
    if a == b:
        raise AppError(ErrorCategory.VALIDATION, "Choose two different people.", status_code=422)
    local = sorted((a, b))
    ids = set(session.scalars(select(Participant.local_id).where(Participant.chat_id == chat.id)))
    if not set(local).issubset(ids):
        raise AppError(
            ErrorCategory.NOT_FOUND, "Both people must be in this chat.", status_code=404
        )
    artifact = find_artifact(session, chat.id, pair_key(settings.gemini_text_model, *local))
    params = {"participant_a": local[0], "participant_b": local[1]}
    job = _latest_job(session, chat.id, PAIR_JOB, params)
    status: Status = (
        "ready"
        if artifact
        else (
            "queued"
            if job and job.status == "queued"
            else "running"
            if job and job.status == "running"
            else "failed"
            if job and job.status == "failed"
            else "not_started"
        )
    )
    result = None
    if artifact:
        data = PairAnalysis.model_validate(artifact.data["result"])
        result = PairResult(
            artifact_id=artifact.id,
            created_at=artifact.created_at,
            participants=cast(list[str], artifact.data["participants"]),
            data=data,
            evidence=_evidence(session, chat.id, cited_ids(data)),
        )
    return PairState(status=status, job=job_out(job) if job else None, result=result)


def start_pair(
    session: Session, chat: Chat, settings: Settings, ai_available: bool, a: str, b: str
) -> tuple[PairState, bool]:
    if not ai_available:
        raise AppError(
            ErrorCategory.AI_UNAVAILABLE, "AI analysis isn't set up on this server yet.", 503
        )
    if chat.ai_consent_at is None:
        raise AppError(ErrorCategory.CONSENT_REQUIRED, AI_CONSENT_REQUIRED, status_code=400)
    if not _map_ready(session, chat, settings):
        raise AppError(
            ErrorCategory.MAP_REQUIRED, "Build the conversation map first.", status_code=409
        )
    state = pair_state(session, chat, settings, a, b)
    if state.status in ("ready", "queued", "running"):
        return state, False
    first, second = sorted((a, b))
    session.add(
        Job(
            chat_id=chat.id,
            kind=PAIR_JOB,
            status=QUEUED,
            params={"participant_a": first, "participant_b": second},
        )
    )
    session.commit()
    return pair_state(session, chat, settings, first, second), True
