"""Generate concise answers from only a bounded set of retrieved messages."""

from __future__ import annotations

import json
from collections.abc import Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.errors import AIError, AIErrorCategory
from app.ai.provider import LLMProvider
from app.ai.serialize import serialise_chat
from app.ai.types import StructuredRequest
from app.core.config import Settings
from app.core.errors import AppError, ErrorCategory
from app.db.models import Chat, Participant
from app.pipeline.ask_schema import AskDraft
from app.prompts.registry import load_prompt
from app.schemas.analysis import EvidenceMessage
from app.schemas.ask import AskResult
from app.services.chat_data import messages_by_ids
from app.services.retrieval import RetrievedMessages

NOT_FOUND_ANSWER = "I couldn't find enough relevant chat evidence to answer that."
UNSUPPORTED_ANSWER = (
    "The AI couldn't back an answer with this chat's messages. Try rephrasing your question."
)


def _check_references(visible_ids: set[str]) -> Callable[[AskDraft], list[str]]:
    def check(draft: AskDraft) -> list[str]:
        problems: list[str] = []
        if draft.answerable and not draft.message_ids:
            problems.append("- message_ids: cite at least one retrieved message for an answer")
        if not draft.answerable and draft.message_ids:
            problems.append("- message_ids: return no citations when the question is unanswerable")
        if not set(draft.message_ids).issubset(visible_ids):
            problems.append("- message_ids: cite only IDs from the retrieved message set")
        return problems

    return check


async def answer_question(
    session: Session,
    chat: Chat,
    question: str,
    retrieved: RetrievedMessages,
    provider: LLMProvider,
    settings: Settings,
) -> AskResult:
    if not retrieved.matches:
        return AskResult(answer=NOT_FOUND_ANSWER, not_found=True, citations=[], evidence={})

    prompt = load_prompt("ask")
    request = StructuredRequest(
        task="ask_question",
        prompt_name=prompt.name,
        prompt_version=prompt.version,
        system=prompt.system,
        user=prompt.render(
            question=json.dumps(question, ensure_ascii=False).replace("<", "\\u003c"),
            messages=serialise_chat(
                retrieved.participants, retrieved.matches, context=retrieved.context
            ),
        ),
        schema=AskDraft,
        model=settings.gemini_fast_model,
        max_output_tokens=900,
        # The model is shown the matches and their context, and may cite any of them.
        extra_checks=_check_references(retrieved.visible_ids),
    )
    try:
        model_result = await provider.generate_structured(request)
    except AIError as exc:
        if exc.category is AIErrorCategory.INVALID_OUTPUT:
            # Still uncheckable after the repair turn: say so rather than show an unbacked answer.
            raise AppError(ErrorCategory.SERVICE_UNAVAILABLE, UNSUPPORTED_ANSWER, 502) from exc
        raise
    draft = model_result.value
    if not draft.answerable:
        return AskResult(answer=NOT_FOUND_ANSWER, not_found=True, citations=[], evidence={})

    rows = messages_by_ids(session, chat.id, draft.message_ids)
    found_ids = {f"m{row.ordinal}" for row in rows}
    if found_ids != set(draft.message_ids):
        raise AppError(
            ErrorCategory.SERVICE_UNAVAILABLE,
            "Some cited messages are no longer available. Please ask again.",
            503,
        )
    participant_rows = session.scalars(
        select(Participant).where(Participant.chat_id == chat.id)
    ).all()
    local = {person.id: person.local_id for person in participant_rows}
    evidence = {
        f"m{row.ordinal}": EvidenceMessage(
            id=f"m{row.ordinal}",
            participant_id=local.get(row.participant_id) if row.participant_id else None,
            sent_at=row.sent_at,
            kind=row.kind,
            text=row.text,
        )
        for row in rows
    }
    return AskResult(
        answer=draft.answer,
        not_found=False,
        citations=draft.message_ids,
        evidence=evidence,
    )
