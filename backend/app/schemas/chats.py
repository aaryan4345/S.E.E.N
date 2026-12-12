"""API response models for chats. External IDs: chat UUID, participant `p<n>`, message `m<n>`."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

ChatTypeLiteral = Literal["group", "direct"]
MessageKindLiteral = Literal[
    "text", "media", "deleted", "poll", "location", "contact", "call", "system"
]


class ParseWarningOut(BaseModel):
    code: str
    message: str
    count: int


class ParticipantOut(BaseModel):
    id: str = Field(description="Stable participant ID within this chat, e.g. 'p1'.")
    display_name: str
    message_count: int


class ChatSummary(BaseModel):
    id: str
    title: str
    chat_type: ChatTypeLiteral
    source_format: str
    message_count: int = Field(description="All lines, including system notifications.")
    participant_message_count: int = Field(description="Messages sent by participants.")
    participant_count: int
    first_message_at: datetime = Field(description="Exporter's local time, as written.")
    last_message_at: datetime
    created_at: datetime
    expires_at: datetime


class ChatDetail(ChatSummary):
    participants: list[ParticipantOut]
    warnings: list[ParseWarningOut]
    kind_counts: dict[str, int]


class ChatList(BaseModel):
    items: list[ChatSummary]


class MessageOut(BaseModel):
    id: str = Field(description="Stable message ID within this chat, e.g. 'm42'.")
    sent_at: datetime
    participant_id: str | None = Field(description="None for system notifications.")
    kind: MessageKindLiteral
    text: str
    is_edited: bool


class MessagePage(BaseModel):
    items: list[MessageOut]
    next_after: int | None = Field(description="Pass as `after` to fetch the next page.")
