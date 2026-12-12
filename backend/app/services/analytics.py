"""Cached deterministic statistics per chat."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.analytics.compute import compute_analytics
from app.analytics.models import ANALYTICS_VERSION, ChatAnalytics
from app.db.models import Chat, ChatAnalyticsRow
from app.services.chat_data import load_chat_data, to_analytics_messages


def get_or_compute_analytics(session: Session, chat: Chat) -> ChatAnalytics:
    row = session.get(ChatAnalyticsRow, chat.id)
    if row is not None and row.version == ANALYTICS_VERSION:
        return ChatAnalytics.model_validate(row.data)
    data = load_chat_data(session, chat)
    analytics = compute_analytics(to_analytics_messages(data), data.participants.keys())
    payload = analytics.model_dump(mode="json")
    if row is None:
        session.add(ChatAnalyticsRow(chat_id=chat.id, version=ANALYTICS_VERSION, data=payload))
    else:
        row.version, row.data = ANALYTICS_VERSION, payload
    session.commit()
    return analytics
