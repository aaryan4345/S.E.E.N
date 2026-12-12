"""Wrapped job and grounded Lore archive state."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AppError, ErrorCategory
from app.db.models import Chat, Job, Participant
from app.jobs.runner import QUEUED
from app.pipeline import intelligence
from app.pipeline.intelligence_schema import ConversationIntelligence, cited_message_ids
from app.pipeline.wrapped import WRAPPED_JOB, wrapped_key
from app.schemas.analysis import EvidenceMessage
from app.schemas.wrapped import LoreState, WrappedState
from app.services.analysis import AI_CONSENT_REQUIRED, job_out
from app.services.artifacts import find_artifact
from app.services.chat_data import messages_by_ids


def _job(session: Session, chat_id: str, year: int, participant_id: str | None) -> Job | None:
    rows = session.scalars(
        select(Job)
        .where(Job.chat_id == chat_id, Job.kind == WRAPPED_JOB)
        .order_by(Job.created_at.desc())
    )
    return next(
        (
            row
            for row in rows
            if row.params.get("year") == year and row.params.get("participant_id") == participant_id
        ),
        None,
    )


def wrapped_state(
    session: Session, chat: Chat, settings: Settings, year: int, participant_id: str | None
) -> WrappedState:
    key = wrapped_key(settings.gemini_text_model, year, participant_id)
    artifact = find_artifact(session, chat.id, key)
    job = _job(session, chat.id, year, participant_id)
    # An in-flight job (including a regeneration of an existing recap) takes priority; a failed
    # regeneration keeps the previous recap visible, and the job's error is still returned.
    state = (
        "queued"
        if job and job.status == QUEUED
        else "running"
        if job and job.status == "running"
        else "ready"
        if artifact
        else "failed"
        if job and job.status == "failed"
        else "not_started"
    )
    return WrappedState(
        status=state,
        year=year,
        participant_id=participant_id,
        job=job_out(job) if job else None,
        artifact_id=artifact.id if artifact else None,
        created_at=artifact.created_at if artifact else None,
        facts=artifact.data.get("facts") if artifact else None,
        narrative=artifact.data.get("narrative") if artifact else None,
    )


def start_wrapped(
    session: Session,
    chat: Chat,
    settings: Settings,
    year: int,
    participant_id: str | None,
    ai_available: bool,
    regenerate: bool = False,
) -> tuple[WrappedState, bool]:
    if not ai_available:
        raise AppError(
            ErrorCategory.AI_UNAVAILABLE, "AI narration isn't set up on this server yet.", 503
        )
    if chat.ai_consent_at is None:
        raise AppError(ErrorCategory.CONSENT_REQUIRED, AI_CONSENT_REQUIRED, 400)
    if participant_id and not session.scalar(
        select(Participant.id).where(
            Participant.chat_id == chat.id, Participant.local_id == participant_id
        )
    ):
        raise AppError(ErrorCategory.NOT_FOUND, "That person isn't in this chat.", 404)
    state = wrapped_state(session, chat, settings, year, participant_id)
    if state.status in ("queued", "running") or (state.status == "ready" and not regenerate):
        return state, False
    session.add(
        Job(
            chat_id=chat.id,
            kind=WRAPPED_JOB,
            status=QUEUED,
            params={
                "year": year,
                "participant_id": participant_id,
                "regenerate": state.status == "ready",
            },
        )
    )
    session.commit()
    return wrapped_state(session, chat, settings, year, participant_id), True


def lore_state(session: Session, chat: Chat, settings: Settings) -> LoreState:
    row = find_artifact(
        session,
        chat.id,
        intelligence.final_key(intelligence.IntelligenceConfig.from_settings(settings)),
    )
    if row is None:
        return LoreState(status="map_required")
    mapping = ConversationIntelligence.model_validate(row.data["result"])
    ids = cited_message_ids(mapping)
    messages = messages_by_ids(session, chat.id, ids)
    people = session.scalars(select(Participant).where(Participant.chat_id == chat.id)).all()
    local = {person.id: person.local_id for person in people}
    evidence = {
        f"m{item.ordinal}": EvidenceMessage(
            id=f"m{item.ordinal}",
            participant_id=(
                local.get(item.participant_id) if item.participant_id is not None else None
            ),
            sent_at=item.sent_at,
            kind=item.kind,
            text=item.text,
        ).model_dump(mode="json")
        for item in messages
    }
    return LoreState(
        status="ready",
        overview=mapping.overview,
        topics=[item.model_dump(mode="json") for item in mapping.topics],
        running_jokes=[item.model_dump(mode="json") for item in mapping.running_jokes],
        references=[item.model_dump(mode="json") for item in mapping.references],
        nicknames=[item.model_dump(mode="json") for item in mapping.nicknames],
        traditions=[item.model_dump(mode="json") for item in mapping.traditions],
        interaction_patterns=[
            item.model_dump(mode="json") for item in mapping.interaction_patterns
        ],
        incidents=[item.model_dump(mode="json") for item in mapping.incidents],
        periods=[item.model_dump(mode="json") for item in mapping.periods],
        evidence=evidence,
    )
