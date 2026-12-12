"""Fictional universe state and job creation."""

from __future__ import annotations

from typing import Any, cast

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AppError, ErrorCategory
from app.db.models import Chat, Job, Participant
from app.jobs.runner import QUEUED
from app.pipeline import intelligence
from app.pipeline.universe import UNIVERSE_JOB, universe_key
from app.pipeline.universe_schema import UniverseConfig, UniverseStored
from app.schemas.analysis import EvidenceMessage
from app.schemas.universe import UniverseResult, UniverseState
from app.services.analysis import AI_CONSENT_REQUIRED, job_out
from app.services.artifacts import find_artifact
from app.services.chat_data import messages_by_ids


def _map_ready(session: Session, chat: Chat, settings: Settings) -> bool:
    return (
        find_artifact(
            session,
            chat.id,
            intelligence.final_key(intelligence.IntelligenceConfig.from_settings(settings)),
        )
        is not None
    )


def _latest_job(session: Session, chat_id: str, config: UniverseConfig) -> Job | None:
    params = config.model_dump()
    rows = session.scalars(
        select(Job)
        .where(Job.chat_id == chat_id, Job.kind == UNIVERSE_JOB)
        .order_by(Job.created_at.desc())
    )
    return next((row for row in rows if row.params.get("config") == params), None)


def _evidence(session: Session, chat_id: str, ids: set[str]) -> dict[str, EvidenceMessage]:
    people = session.scalars(select(Participant).where(Participant.chat_id == chat_id)).all()
    local = {person.id: person.local_id for person in people}
    return {
        f"m{message.ordinal}": EvidenceMessage(
            id=f"m{message.ordinal}",
            participant_id=local.get(message.participant_id) if message.participant_id else None,
            sent_at=message.sent_at,
            kind=message.kind,
            text=message.text,
        )
        for message in messages_by_ids(session, chat_id, ids)
    }


def universe_state(
    session: Session,
    chat: Chat,
    settings: Settings,
    config: UniverseConfig,
    ai_available: bool,
) -> UniverseState:
    artifact = find_artifact(session, chat.id, universe_key(settings.gemini_text_model, config))
    job = _latest_job(session, chat.id, config)
    status = (
        "ready"
        if artifact
        else "queued"
        if job and job.status == QUEUED
        else "running"
        if job and job.status == "running"
        else "failed"
        if job and job.status == "failed"
        else "not_started"
    )
    result = None
    if artifact is not None:
        result_data = cast(dict[str, Any], artifact.data["result"])
        ids = {
            mid for item in result_data.get("cast", []) for mid in item.get("message_ids", [])
        } | {
            mid
            for item in result_data.get("compatibility", [])
            for mid in item.get("message_ids", [])
        }
        result = UniverseResult(
            artifact_id=artifact.id,
            created_at=artifact.created_at,
            config=UniverseConfig.model_validate(artifact.data["config"]),
            data=UniverseStored.model_validate(artifact.data["result"]),
            evidence=_evidence(session, chat.id, ids),
        )
    group_ready = chat.chat_type == "group" and artifact_ready_group(session, chat, settings)
    return UniverseState(
        status=status,
        config=config,
        ai_available=ai_available,
        map_ready=_map_ready(session, chat, settings),
        group_ready=group_ready,
        job=job_out(job) if job else None,
        result=result,
    )


def artifact_ready_group(session: Session, chat: Chat, settings: Settings) -> bool:
    from app.pipeline.group import group_key

    return find_artifact(session, chat.id, group_key(settings.gemini_text_model)) is not None


def start_universe(
    session: Session,
    chat: Chat,
    settings: Settings,
    config: UniverseConfig,
    ai_available: bool,
) -> tuple[UniverseState, bool]:
    if chat.chat_type != "group":
        raise AppError(
            ErrorCategory.VALIDATION, "Fictional universes are available for group chats.", 422
        )
    if not ai_available:
        raise AppError(
            ErrorCategory.AI_UNAVAILABLE, "AI analysis isn't set up on this server yet.", 503
        )
    if chat.ai_consent_at is None:
        raise AppError(ErrorCategory.CONSENT_REQUIRED, AI_CONSENT_REQUIRED, 400)
    if not _map_ready(session, chat, settings):
        raise AppError(ErrorCategory.MAP_REQUIRED, "Build the conversation map first.", 409)
    if not artifact_ready_group(session, chat, settings):
        raise AppError(ErrorCategory.VALIDATION, "Build the group portrait first.", 409)
    state = universe_state(session, chat, settings, config, ai_available)
    if state.status in ("ready", "queued", "running"):
        return state, False
    session.add(
        Job(
            chat_id=chat.id,
            kind=UNIVERSE_JOB,
            status=QUEUED,
            params={"config": config.model_dump()},
        )
    )
    session.commit()
    return universe_state(session, chat, settings, config, ai_available), True
