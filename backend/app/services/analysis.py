"""Starting and reading analysis jobs (business logic for the analysis routes)."""

from __future__ import annotations

from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError, ErrorCategory
from app.db.models import Artifact, BrowserSession, Chat, Job, Participant, utcnow
from app.jobs.runner import QUEUED
from app.pipeline.intelligence import JOB_KIND, IntelligenceConfig, final_key
from app.pipeline.intelligence_schema import ConversationIntelligence, cited_message_ids
from app.schemas.analysis import (
    EvidenceMessage,
    IntelligenceResult,
    IntelligenceState,
    JobOut,
)
from app.services.artifacts import find_artifact
from app.services.chat_data import messages_by_ids

AI_CONSENT_REQUIRED = (
    "Please confirm you agree to send this chat to Google Gemini for analysis before starting."
)


def job_out(job: Job) -> JobOut:
    return JobOut.model_validate(job, from_attributes=True)


def latest_job(session: Session, chat_id: str, kind: str) -> Job | None:
    return session.scalar(
        select(Job)
        .where(Job.chat_id == chat_id, Job.kind == kind)
        .order_by(Job.created_at.desc())
        .limit(1)
    )


def get_owned_job(session: Session, owner: BrowserSession, job_id: str) -> Job:
    job = session.scalar(
        select(Job)
        .join(Chat, Chat.id == Job.chat_id)
        .where(Job.id == job_id, Chat.owner_session_id == owner.id, Chat.expires_at > utcnow())
    )
    if job is None:
        raise AppError(ErrorCategory.NOT_FOUND, "Job not found.", status_code=404)
    return job


def _result(session: Session, chat: Chat, artifact: Artifact) -> IntelligenceResult:
    data = ConversationIntelligence.model_validate(artifact.data["result"])
    local_by_pk = {p.id: p.local_id for p in chat_participants(session, chat.id)}
    evidence = {
        f"m{m.ordinal}": EvidenceMessage(
            id=f"m{m.ordinal}",
            participant_id=local_by_pk.get(m.participant_id) if m.participant_id else None,
            sent_at=m.sent_at,
            kind=m.kind,
            text=m.text,
        )
        for m in messages_by_ids(session, chat.id, cited_message_ids(data))
    }
    parts = artifact.data.get("parts", 1)
    return IntelligenceResult(
        artifact_id=artifact.id,
        created_at=artifact.created_at,
        model_id=artifact.model_id,
        prompt_version=artifact.prompt_version,
        parts=parts if isinstance(parts, int) else 1,
        data=data,
        evidence=evidence,
    )


def chat_participants(session: Session, chat_id: str) -> list[Participant]:
    return list(session.scalars(select(Participant).where(Participant.chat_id == chat_id)))


def intelligence_state(
    session: Session, chat: Chat, config: IntelligenceConfig, ai_available: bool
) -> IntelligenceState:
    artifact = find_artifact(session, chat.id, final_key(config))
    job = latest_job(session, chat.id, JOB_KIND)
    status: Literal["not_started", "queued", "running", "failed", "ready"]
    if artifact is not None:
        status = "ready"
    elif job is None:
        status = "not_started"
    elif job.status == "queued":
        status = "queued"
    elif job.status == "running":
        status = "running"
    elif job.status == "failed":
        status = "failed"
    else:  # succeeded under an older cache key (e.g. the model changed): offer to run again
        status = "not_started"
    return IntelligenceState(
        status=status,
        ai_available=ai_available,
        ai_consent_at=chat.ai_consent_at,
        job=job_out(job) if job else None,
        result=_result(session, chat, artifact) if artifact else None,
    )


def start_intelligence(
    session: Session, chat: Chat, consent: bool, config: IntelligenceConfig, ai_available: bool
) -> tuple[IntelligenceState, bool]:
    """Return (state, created_new_job)."""
    if not ai_available:
        raise AppError(
            ErrorCategory.AI_UNAVAILABLE,
            "AI analysis isn't set up on this server yet.",
            status_code=503,
        )
    if chat.ai_consent_at is None:
        if not consent:
            raise AppError(ErrorCategory.CONSENT_REQUIRED, AI_CONSENT_REQUIRED, status_code=400)
        chat.ai_consent_at = utcnow()
        session.commit()
    state = intelligence_state(session, chat, config, ai_available)
    if state.status in ("ready", "queued", "running"):
        return state, False
    session.add(Job(chat_id=chat.id, kind=JOB_KIND, status=QUEUED, params={}))
    session.commit()
    return intelligence_state(session, chat, config, ai_available), True
