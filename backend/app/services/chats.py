"""Chat persistence and retrieval. Every query is scoped to the owning browser session."""

from __future__ import annotations

import re
import unicodedata
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import cast

from sqlalchemy import delete, func, insert, select, text
from sqlalchemy.orm import Session

from app.core.errors import AppError, ErrorCategory
from app.db.models import BrowserSession, Chat, Message, Participant, utcnow
from app.db.session import scrub_after_delete
from app.parsing import patterns
from app.parsing.models import PARSER_VERSION, ChatType, ParsedChat
from app.schemas.chats import (
    ChatDetail,
    ChatSummary,
    ChatTypeLiteral,
    MessageKindLiteral,
    MessageOut,
    MessagePage,
    ParseWarningOut,
    ParticipantOut,
)
from app.services.image_storage import delete_chat_images

_MAX_TITLE = 120
_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]")


def as_utc(value: datetime) -> datetime:
    """SQLite returns naive datetimes; values we stored as UTC get their tzinfo back."""
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def sanitise_filename(raw: str | None) -> str | None:
    """Keep only a display-safe base name. Never used as a filesystem path."""
    if not raw:
        return None
    name = raw.replace("\\", "/").rsplit("/", 1)[-1]
    name = _CONTROL_CHARS.sub("", unicodedata.normalize("NFC", name)).strip()
    return name[:255] or None


def derive_title(parsed: ParsedChat, filename: str | None) -> str:
    if parsed.group_subject:
        return _clip(parsed.group_subject)
    if filename:
        stem = filename.rsplit(".", 1)[0]
        match = patterns.FILENAME_TITLE.match(stem)
        if match:
            return _clip(match["title"])
    names = [p.display_name for p in parsed.participants]
    if parsed.chat_type is ChatType.DIRECT and len(names) == 2:
        return _clip(f"{names[0]} & {names[1]}")
    if len(names) == 1:
        return _clip(names[0])
    return "Group chat"


def _clip(value: str) -> str:
    value = " ".join(value.split())
    return value if len(value) <= _MAX_TITLE else value[: _MAX_TITLE - 1] + "…"


def create_chat(
    db: Session,
    owner: BrowserSession,
    parsed: ParsedChat,
    filename: str | None,
    retention_days: int,
) -> Chat:
    now = utcnow()
    chat = Chat(
        owner_session_id=owner.id,
        title=derive_title(parsed, filename),
        chat_type=parsed.chat_type.value,
        source_format=parsed.source_format.label,
        parser_version=PARSER_VERSION,
        message_count=len(parsed.messages),
        participant_message_count=sum(p.message_count for p in parsed.participants),
        first_message_at=parsed.messages[0].timestamp,
        last_message_at=max(m.timestamp for m in parsed.messages),
        warnings=[
            {"code": w.code, "message": w.message, "count": w.count} for w in parsed.warnings
        ],
        created_at=now,
        expires_at=now + timedelta(days=retention_days),
    )
    db.add(chat)
    db.flush()

    participant_ids: dict[str, str] = {}
    for parsed_participant in parsed.participants:
        participant = Participant(
            chat_id=chat.id,
            local_id=parsed_participant.local_id,
            display_name=parsed_participant.display_name[:200],
            message_count=parsed_participant.message_count,
            first_message_ordinal=parsed_participant.first_ordinal,
        )
        db.add(participant)
        db.flush()
        participant_ids[parsed_participant.key] = participant.id

    rows = [
        {
            "chat_id": chat.id,
            "ordinal": m.ordinal,
            "sent_at": m.timestamp,
            "participant_id": participant_ids[m.sender_key] if m.sender_key else None,
            "kind": m.kind.value,
            "text": m.text,
            "is_edited": m.is_edited,
        }
        for m in parsed.messages
    ]
    for start in range(0, len(rows), 5000):
        db.execute(insert(Message), rows[start : start + 5000])
    # Search index (migration 0007): one bulk statement in the same transaction as the rows.
    db.execute(
        text(
            "INSERT INTO messages_fts(rowid, text) SELECT id, text FROM messages "
            "WHERE chat_id = :chat_id"
        ),
        {"chat_id": chat.id},
    )
    db.commit()
    return chat


def get_owned_chat(db: Session, owner: BrowserSession, chat_id: str) -> Chat:
    """Return the caller's live chat or raise 404 (also for other sessions' chats)."""
    chat = db.scalar(
        select(Chat).where(
            Chat.id == chat_id,
            Chat.owner_session_id == owner.id,
            Chat.expires_at > utcnow(),
        )
    )
    if chat is None:
        raise AppError(ErrorCategory.NOT_FOUND, "Chat not found.", status_code=404)
    return chat


def list_chats(db: Session, owner: BrowserSession) -> list[ChatSummary]:
    chats = db.scalars(
        select(Chat)
        .where(Chat.owner_session_id == owner.id, Chat.expires_at > utcnow())
        .order_by(Chat.created_at.desc())
    ).all()
    counts = dict(
        db.execute(
            select(Participant.chat_id, func.count())
            .where(Participant.chat_id.in_([c.id for c in chats]))
            .group_by(Participant.chat_id)
        ).all()
    )
    return [_summary(chat, counts.get(chat.id, 0)) for chat in chats]


def chat_detail(db: Session, chat: Chat) -> ChatDetail:
    participants = db.scalars(
        select(Participant)
        .where(Participant.chat_id == chat.id)
        .order_by(Participant.first_message_ordinal)
    ).all()
    kind_counts = dict(
        db.execute(
            select(Message.kind, func.count())
            .where(Message.chat_id == chat.id)
            .group_by(Message.kind)
        ).all()
    )
    summary = _summary(chat, len(participants))
    return ChatDetail(
        **summary.model_dump(),
        participants=[
            ParticipantOut(
                id=p.local_id, display_name=p.display_name, message_count=p.message_count
            )
            for p in participants
        ],
        warnings=[ParseWarningOut.model_validate(w) for w in chat.warnings],
        kind_counts=kind_counts,
    )


def message_page(
    db: Session, chat: Chat, after: int, limit: int, participant_local_id: str | None
) -> MessagePage:
    participant_lookup = dict(
        db.execute(
            select(Participant.id, Participant.local_id).where(Participant.chat_id == chat.id)
        ).all()
    )
    query = select(Message).where(Message.chat_id == chat.id, Message.ordinal > after)
    if participant_local_id is not None:
        participant_db_id = next(
            (pid for pid, local in participant_lookup.items() if local == participant_local_id),
            None,
        )
        if participant_db_id is None:
            raise AppError(ErrorCategory.NOT_FOUND, "Participant not found.", status_code=404)
        query = query.where(Message.participant_id == participant_db_id)
    rows = db.scalars(query.order_by(Message.ordinal).limit(limit + 1)).all()
    has_more = len(rows) > limit
    rows = rows[:limit]
    return MessagePage(
        items=[
            MessageOut(
                id=f"m{m.ordinal}",
                sent_at=m.sent_at,
                participant_id=participant_lookup.get(m.participant_id)
                if m.participant_id
                else None,
                kind=cast(MessageKindLiteral, m.kind),
                text=m.text,
                is_edited=m.is_edited,
            )
            for m in rows
        ],
        next_after=rows[-1].ordinal if has_more and rows else None,
    )


def delete_chat(db: Session, chat: Chat, data_dir: Path | None = None) -> None:
    db.execute(delete(Chat).where(Chat.id == chat.id))
    db.commit()
    scrub_after_delete(db)
    if data_dir is not None:
        delete_chat_images(data_dir, chat.id)


def delete_session_data(db: Session, owner: BrowserSession, data_dir: Path | None = None) -> None:
    """Delete the session; chats, participants and messages cascade."""
    chat_ids = list(db.scalars(select(Chat.id).where(Chat.owner_session_id == owner.id)))
    db.execute(delete(BrowserSession).where(BrowserSession.id == owner.id))
    db.commit()
    scrub_after_delete(db)
    if data_dir is not None:
        for chat_id in chat_ids:
            delete_chat_images(data_dir, chat_id)


def purge_expired_chats(
    db: Session, now: datetime | None = None, data_dir: Path | None = None
) -> int:
    expired_ids = list(db.scalars(select(Chat.id).where(Chat.expires_at <= (now or utcnow()))))
    result = db.execute(delete(Chat).where(Chat.expires_at <= (now or utcnow())))
    db.commit()
    if expired_ids:
        scrub_after_delete(db)
    if data_dir is not None:
        for chat_id in expired_ids:
            delete_chat_images(data_dir, chat_id)
    return int(result.rowcount or 0)  # type: ignore[attr-defined]


def _summary(chat: Chat, participant_count: int) -> ChatSummary:
    return ChatSummary(
        id=chat.id,
        title=chat.title,
        chat_type=cast(ChatTypeLiteral, chat.chat_type),
        source_format=chat.source_format,
        message_count=chat.message_count,
        participant_message_count=chat.participant_message_count,
        participant_count=participant_count,
        first_message_at=chat.first_message_at,
        last_message_at=chat.last_message_at,
        created_at=as_utc(chat.created_at),
        expires_at=as_utc(chat.expires_at),
    )
