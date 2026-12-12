"""Cached deterministic statistics per chat.

Statistics for a very large chat take tens of seconds, so they are never computed inside the stats
request: an upload starts the computation in the background, and ``GET /stats`` reports
"computing" until the cached result exists. A per-chat lock makes concurrent callers (the
background task, a job, another request) wait for one computation instead of repeating it.
"""

from __future__ import annotations

import logging
import threading

from sqlalchemy.orm import Session

from app.analytics.compute import compute_analytics
from app.analytics.models import ANALYTICS_VERSION, ChatAnalytics
from app.core.logging import log_fields
from app.db.models import Chat, ChatAnalyticsRow
from app.db.session import Database
from app.services.chat_data import load_chat_data, to_analytics_messages

logger = logging.getLogger("app.analytics")

_registry_lock = threading.Lock()
_chat_locks: dict[str, threading.Lock] = {}


def _lock_for(chat_id: str) -> threading.Lock:
    with _registry_lock:
        return _chat_locks.setdefault(chat_id, threading.Lock())


def _release(chat_id: str, lock: threading.Lock) -> None:
    lock.release()
    with _registry_lock:
        # Drop idle locks so the registry does not grow with every chat ever uploaded.
        if _chat_locks.get(chat_id) is lock and not lock.locked():
            del _chat_locks[chat_id]


def cached_analytics(session: Session, chat: Chat) -> ChatAnalytics | None:
    row = session.get(ChatAnalyticsRow, chat.id)
    if row is not None and row.version == ANALYTICS_VERSION:
        return ChatAnalytics.model_validate(row.data)
    return None


def is_computing(chat_id: str) -> bool:
    with _registry_lock:
        lock = _chat_locks.get(chat_id)
    return lock is not None and lock.locked()


def get_or_compute_analytics(session: Session, chat: Chat) -> ChatAnalytics:
    cached = cached_analytics(session, chat)
    if cached is not None:
        return cached
    lock = _lock_for(chat.id)
    lock.acquire()
    try:
        session.expire_all()  # another holder of the lock may have just saved the result
        cached = cached_analytics(session, chat)
        if cached is not None:
            return cached
        data = load_chat_data(session, chat)
        analytics = compute_analytics(to_analytics_messages(data), data.participants.keys())
        payload = analytics.model_dump(mode="json")
        row = session.get(ChatAnalyticsRow, chat.id)
        if row is None:
            session.add(ChatAnalyticsRow(chat_id=chat.id, version=ANALYTICS_VERSION, data=payload))
        else:
            row.version, row.data = ANALYTICS_VERSION, payload
        session.commit()
        return analytics
    finally:
        _release(chat.id, lock)


def precompute_analytics(db: Database, chat_id: str) -> None:
    """Background task: compute and cache statistics. Failures are logged (type only)."""
    try:
        with db.session_factory() as session:
            chat = session.get(Chat, chat_id)
            if chat is None:  # deleted before we got to it
                return
            get_or_compute_analytics(session, chat)
    except Exception as exc:  # a later stats request retries; never crash the worker thread
        logger.error(
            "analytics precompute failed",
            extra=log_fields(chat_id=chat_id, exc_type=type(exc).__name__),
        )
