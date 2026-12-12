"""Read a chat's stored messages in the shapes the analytics and AI stages need."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.serialize import PromptMessage
from app.analytics.models import AnalyticsMessage
from app.db.models import Chat, Message, Participant


@dataclass(frozen=True)
class ChatData:
    chat_id: str
    chat_type: str
    participants: dict[str, str]  # local id -> display name, in first-appearance order
    messages: list[PromptMessage]
    edited: set[int]

    @property
    def message_ids(self) -> set[str]:
        return {m.id for m in self.messages}


def load_chat_data(session: Session, chat: Chat) -> ChatData:
    people = session.execute(
        select(Participant.id, Participant.local_id, Participant.display_name)
        .where(Participant.chat_id == chat.id)
        .order_by(Participant.first_message_ordinal)
    ).all()
    local_by_pk = {pk: local for pk, local, _ in people}
    rows = session.execute(
        select(
            Message.ordinal,
            Message.sent_at,
            Message.participant_id,
            Message.kind,
            Message.text,
            Message.is_edited,
        )
        .where(Message.chat_id == chat.id)
        .order_by(Message.ordinal)
    ).all()
    messages = [
        PromptMessage(
            id=f"m{ordinal}",
            sent_at=sent_at,
            participant_id=local_by_pk.get(pid) if pid else None,
            kind=kind,
            text=text,
        )
        for ordinal, sent_at, pid, kind, text, _ in rows
    ]
    return ChatData(
        chat_id=chat.id,
        chat_type=chat.chat_type,
        participants={local: name for _, local, name in people},
        messages=messages,
        edited={ordinal for ordinal, *_rest, is_edited in rows if is_edited},
    )


def to_analytics_messages(data: ChatData) -> list[AnalyticsMessage]:
    return [
        AnalyticsMessage(
            ordinal=int(m.id[1:]),
            sent_at=m.sent_at,
            participant=m.participant_id,
            kind=m.kind,
            text=m.text,
            is_edited=int(m.id[1:]) in data.edited,
        )
        for m in data.messages
    ]


def messages_by_ids(session: Session, chat_id: str, ids: Iterable[str]) -> list[Message]:
    ordinals = sorted({int(i[1:]) for i in ids if i.startswith("m") and i[1:].isdigit()})
    if not ordinals:
        return []
    found: list[Message] = []
    for start in range(0, len(ordinals), 500):  # stay under SQLite's variable limit
        found += session.scalars(
            select(Message).where(
                Message.chat_id == chat_id, Message.ordinal.in_(ordinals[start : start + 500])
            )
        ).all()
    return sorted(found, key=lambda m: m.ordinal)
