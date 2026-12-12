"""Ask AI readiness, consent and bounded retrieval orchestration."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError, ErrorCategory
from app.db.models import Chat, Participant, utcnow
from app.schemas.ask import AskRequest, AskStatus
from app.services.analysis import AI_CONSENT_REQUIRED
from app.services.retrieval import RetrievedMessages, retrieve_messages


def ask_status(chat: Chat, ai_available: bool) -> AskStatus:
    return AskStatus(ai_available=ai_available, ai_consent_at=chat.ai_consent_at)


def prepare_question(
    session: Session,
    chat: Chat,
    body: AskRequest,
    ai_available: bool,
) -> RetrievedMessages:
    if not ai_available:
        raise AppError(
            ErrorCategory.AI_UNAVAILABLE, "AI analysis isn't set up on this server yet.", 503
        )
    question = body.question.strip()
    if not question:
        raise AppError(ErrorCategory.VALIDATION, "Enter a question first.", 422)
    if body.participant_id is not None and not session.scalar(
        select(Participant.id).where(
            Participant.chat_id == chat.id, Participant.local_id == body.participant_id
        )
    ):
        raise AppError(ErrorCategory.NOT_FOUND, "That person isn't in this chat.", 404)
    if chat.ai_consent_at is None:
        if not body.consent:
            raise AppError(ErrorCategory.CONSENT_REQUIRED, AI_CONSENT_REQUIRED, 400)
        chat.ai_consent_at = utcnow()
        session.commit()
    return retrieve_messages(session, chat, question, body.participant_id)
