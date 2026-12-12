"""Analytics output. Every number here is measured from stored messages, never generated."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, Field

# v2 (Phase 5): a message counts as a question when any sentence in it ends with "?".
ANALYTICS_VERSION = "analytics_v2"


class AnalyticsMessage(BaseModel):
    """Minimal message view the analytics functions need (decoupled from the ORM)."""

    ordinal: int
    sent_at: datetime
    participant: str | None  # "p1"; None for system notifications
    kind: str
    text: str
    is_edited: bool = False


class Totals(BaseModel):
    messages: int = Field(description="All lines, including WhatsApp notifications")
    participant_messages: int
    words: int
    kind_counts: dict[str, int]
    edited: int
    active_days: int
    span_days: int
    first_at: datetime | None
    last_at: datetime | None
    messages_per_active_day: float
    longest_daily_streak: int
    conversations: int


class ParticipantStats(BaseModel):
    id: str
    messages: int
    share: float
    words: int
    avg_words: float
    media: int
    deleted: int
    edited: int
    emoji: int
    questions: int
    links: int
    active_days: int
    first_message_at: datetime | None
    last_message_at: datetime | None
    busiest_hour: int | None
    conversations_started: int
    replies: int
    median_reply_minutes: float | None = Field(
        description="Median gap when answering someone else within a conversation; "
        "None when there are fewer than 3 replies"
    )


class MonthCount(BaseModel):
    month: str  # "2024-06"
    total: int
    by_participant: dict[str, int]


class DayCount(BaseModel):
    day: date
    count: int


class Session(BaseModel):
    start_id: str
    end_id: str
    start_at: datetime
    messages: int
    participants: int
    duration_minutes: float


class Silence(BaseModel):
    before_id: str
    after_id: str
    start_at: datetime
    end_at: datetime
    days: float


class ReplyPair(BaseModel):
    replier: str
    replied_to: str
    count: int


class EmojiCount(BaseModel):
    emoji: str
    count: int


class Phrase(BaseModel):
    phrase: str
    messages: int
    distinct_days: int
    top_participant: str
    top_share: float
    first_message_id: str


class ChatAnalytics(BaseModel):
    version: str = ANALYTICS_VERSION
    conversation_gap_minutes: int
    totals: Totals
    participants: list[ParticipantStats]
    by_month: list[MonthCount]
    by_day: list[DayCount]
    by_hour: list[int]
    by_hour_participant: dict[str, list[int]]
    by_weekday: list[int]  # Monday = 0
    busiest_day: DayCount | None
    longest_conversation: Session | None
    longest_silences: list[Silence]
    reply_pairs: list[ReplyPair]
    top_emoji: list[EmojiCount]
    emoji_by_participant: dict[str, list[EmojiCount]]
    recurring_phrases: list[Phrase]
    signature_phrases: dict[str, list[Phrase]]
