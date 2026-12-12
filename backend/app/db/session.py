"""Engine and session factory. SQLite runs in WAL mode with foreign keys enforced.

Deleted chats must not linger on disk: ``secure_delete`` zeroes freed pages, and
``scrub_after_delete`` drops deleted entries from the search index and truncates the WAL, which
otherwise keeps old copies of the deleted pages.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings


def _sqlite_pragmas(dbapi_connection: Any, _: Any) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA busy_timeout=5000")
    cursor.execute("PRAGMA secure_delete=ON")
    cursor.close()


def ensure_sqlite_directory(url: str) -> None:
    """Create the parent directory of a file-based SQLite database (owner-only permissions)."""
    if url.startswith("sqlite:///"):
        db_path = url.removeprefix("sqlite:///")
        if db_path and db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True, mode=0o700)


def create_db_engine(settings: Settings) -> Engine:
    url = settings.resolved_database_url
    if url.startswith("sqlite"):
        ensure_sqlite_directory(url)
        engine = create_engine(url, connect_args={"check_same_thread": False})
        event.listen(engine, "connect", _sqlite_pragmas)
        return engine
    return create_engine(url, pool_pre_ping=True)


def scrub_after_delete(session: Session) -> None:
    """Remove traces of just-deleted rows that SQLite would otherwise keep on disk.

    1. ``optimize`` rewrites the FTS index without the deleted messages' words (a plain FTS delete
       only adds a tombstone). Cost grows with the whole index: ~0.4 s at 460k messages.
    2. ``wal_checkpoint(TRUNCATE)`` empties the WAL, which holds copies of the deleted pages. If
       another connection is reading, it can't complete now; later checkpoints overwrite the WAL.
    """
    if session.get_bind().dialect.name != "sqlite":
        return
    session.execute(text("INSERT INTO messages_fts(messages_fts) VALUES ('optimize')"))
    session.commit()
    session.execute(text("PRAGMA wal_checkpoint(TRUNCATE)"))


class Database:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.engine = create_db_engine(settings)
        self.session_factory = sessionmaker(bind=self.engine, expire_on_commit=False)

    def session(self) -> Iterator[Session]:
        with self.session_factory() as db:
            yield db

    def ping(self) -> bool:
        try:
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True
        except Exception:
            return False
