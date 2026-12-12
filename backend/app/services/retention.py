"""Background deletion of chats past their retention period."""

from __future__ import annotations

import asyncio
import logging

from starlette.concurrency import run_in_threadpool

from app.core.logging import log_fields
from app.db.session import Database
from app.services.chats import purge_expired_chats

logger = logging.getLogger("app.retention")


def sweep_once(database: Database) -> int:
    with database.session_factory() as db:
        return purge_expired_chats(db, data_dir=database.settings.data_dir)


async def run_retention_sweeper(database: Database, interval_seconds: float) -> None:
    """Delete expired chats at startup and then every `interval_seconds`."""
    while True:
        try:
            deleted = await run_in_threadpool(sweep_once, database)
            if deleted:
                logger.info("expired chats deleted", extra=log_fields(count=deleted))
        except Exception as exc:  # keep sweeping; never crash the app over cleanup
            logger.error("retention sweep failed", extra=log_fields(exc_type=type(exc).__name__))
        await asyncio.sleep(interval_seconds)
