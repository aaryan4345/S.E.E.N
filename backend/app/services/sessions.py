"""Anonymous browser sessions: random cookie token, only its SHA-256 hash is persisted."""

from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import BrowserSession, utcnow

_TOKEN_BYTES = 32
_MAX_TOKEN_LENGTH = 128


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class ResolvedSession:
    record: BrowserSession
    new_token: str | None  # set only when a new session was created and a cookie must be issued


def resolve_session(db: Session, presented_token: str | None) -> ResolvedSession:
    """Return the session for a presented cookie token, creating a fresh one if absent/unknown."""
    if presented_token and len(presented_token) <= _MAX_TOKEN_LENGTH:
        record = db.scalar(
            select(BrowserSession).where(BrowserSession.token_hash == hash_token(presented_token))
        )
        if record is not None:
            record.last_seen_at = utcnow()
            db.commit()
            return ResolvedSession(record=record, new_token=None)

    token = secrets.token_urlsafe(_TOKEN_BYTES)
    record = BrowserSession(token_hash=hash_token(token))
    db.add(record)
    db.commit()
    return ResolvedSession(record=record, new_token=token)
