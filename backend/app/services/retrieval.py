"""Bounded lexical retrieval from the owner-scoped FTS5 message index."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.ai.serialize import PromptMessage
from app.core.errors import AppError, ErrorCategory
from app.db.models import Chat, Participant

MAX_QUERY_TERMS = 12
MAX_MATCHES = 8
CONTEXT_RADIUS = 1
_QUERY_STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "did",
    "do",
    "does",
    "for",
    "from",
    "has",
    "have",
    "he",
    "her",
    "him",
    "i",
    "in",
    "is",
    "it",
    "me",
    "my",
    "of",
    "on",
    "our",
    "she",
    "that",
    "the",
    "their",
    "them",
    "they",
    "this",
    "to",
    "was",
    "we",
    "were",
    "what",
    "when",
    "where",
    "which",
    "who",
    "why",
    "with",
    "you",
    "your",
    "kya",
    "hai",
    "hain",
    "tha",
    "thi",
    "thee",
    "ka",
    "ki",
    "ke",
    "ko",
    "mein",
    "par",
    "se",
    "ya",
}


@dataclass(frozen=True)
class RetrievedMessages:
    participants: dict[str, str]
    matches: list[PromptMessage]
    context: list[PromptMessage]

    @property
    def matched_ids(self) -> set[str]:
        return {message.id for message in self.matches}

    @property
    def visible_ids(self) -> set[str]:
        """Every message the model is shown: the matches and their surrounding context."""
        return self.matched_ids | {message.id for message in self.context}


def fts_query(question: str, *, require_all: bool) -> str:
    """Convert user text to quoted FTS terms; never pass FTS operators through unescaped."""
    terms = [
        term
        for term in dict.fromkeys(re.findall(r"[\w]+", question, flags=re.UNICODE))
        if term.casefold() not in _QUERY_STOPWORDS
    ][:MAX_QUERY_TERMS]
    joiner = " AND " if require_all else " OR "
    return joiner.join(f'"{term.replace(chr(34), chr(34) * 2)}"' for term in terms)


def _search(
    session: Session, chat_id: str, expression: str, participant_id: str | None
) -> list[PromptMessage]:
    if not expression:
        return []
    participant_filter = " AND p.local_id = :participant_id" if participant_id else ""
    rows = session.execute(
        text(
            "SELECT m.ordinal, m.sent_at, p.local_id AS participant_local_id, m.kind, m.text "
            "FROM messages_fts "
            "JOIN messages AS m ON m.id = messages_fts.rowid "
            "LEFT JOIN participants AS p ON p.id = m.participant_id "
            "WHERE messages_fts MATCH :expression AND m.chat_id = :chat_id"
            + participant_filter
            + " ORDER BY bm25(messages_fts), m.ordinal LIMIT :limit"
        ),
        {
            "expression": expression,
            "chat_id": chat_id,
            "participant_id": participant_id,
            "limit": MAX_MATCHES,
        },
    ).mappings()
    return [
        PromptMessage(
            id=f"m{row['ordinal']}",
            sent_at=_as_datetime(row["sent_at"]),
            participant_id=row["participant_local_id"],
            kind=row["kind"],
            text=row["text"],
        )
        for row in rows
    ]


def _as_datetime(value: object) -> datetime:
    return value if isinstance(value, datetime) else datetime.fromisoformat(str(value))


def retrieve_messages(
    session: Session, chat: Chat, question: str, participant_id: str | None = None
) -> RetrievedMessages:
    people = (
        session.query(Participant.local_id, Participant.display_name)
        .filter_by(chat_id=chat.id)
        .order_by(Participant.first_message_ordinal)
        .all()
    )
    participants = {local_id: name for local_id, name in people}
    if participant_id is not None and participant_id not in participants:
        raise AppError(ErrorCategory.NOT_FOUND, "That person isn't in this chat.", 404)

    matches = _search(session, chat.id, fts_query(question, require_all=True), participant_id)
    if not matches:
        matches = _search(session, chat.id, fts_query(question, require_all=False), participant_id)
    if not matches:
        return RetrievedMessages(participants, [], [])

    ordinals = {int(message.id[1:]) for message in matches}
    expanded = {
        ordinal + offset
        for ordinal in ordinals
        for offset in range(-CONTEXT_RADIUS, CONTEXT_RADIUS + 1)
        if ordinal + offset >= 0
    }
    rows = (
        session.execute(
            text(
                "SELECT m.ordinal, m.sent_at, p.local_id AS participant_local_id, m.kind, m.text "
                "FROM messages AS m LEFT JOIN participants AS p ON p.id = m.participant_id "
                "WHERE m.chat_id = :chat_id AND m.ordinal IN ("
                + ",".join(f":ordinal_{index}" for index in range(len(expanded)))
                + ") ORDER BY m.ordinal"
            ),
            {
                "chat_id": chat.id,
                **{f"ordinal_{i}": value for i, value in enumerate(sorted(expanded))},
            },
        )
        .mappings()
        .all()
    )
    window = [
        PromptMessage(
            id=f"m{row['ordinal']}",
            sent_at=_as_datetime(row["sent_at"]),
            participant_id=row["participant_local_id"],
            kind=row["kind"],
            text=row["text"],
        )
        for row in rows
    ]
    match_ids = {message.id for message in matches}
    context = [message for message in window if message.id not in match_ids]
    used_participant_ids = {
        message.participant_id for message in [*matches, *context] if message.participant_id
    }
    prompt_participants = {
        local_id: name
        for local_id, name in participants.items()
        if local_id in used_participant_ids
    }
    return RetrievedMessages(prompt_participants, matches, context)
