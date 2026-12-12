"""A small persistent job runner.

- Jobs live in the ``jobs`` table, so status survives page reloads and server restarts.
- One job runs at a time (the free Gemini tier rewards sequential calls).
- Progress is written only by real pipeline steps through ``JobContext``.
- On startup, jobs left ``running`` by a crash or restart are marked failed (``interrupted``) so
  they can be retried; nothing is ever silently marked complete.
- If the job's chat is deleted mid-run, the job row disappears (cascade) and the handler stops.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select, update

from app.ai.errors import AIError
from app.core.logging import log_fields
from app.db.models import Job, utcnow
from app.db.session import Database

logger = logging.getLogger("app.jobs")

QUEUED, RUNNING, SUCCEEDED, FAILED = "queued", "running", "succeeded", "failed"
ACTIVE_STATUSES = (QUEUED, RUNNING)
INTERRUPTED = "interrupted"
INTERNAL = "internal"
_INTERNAL_MESSAGE = "Something went wrong on our side while analysing. Please try again."
_INTERRUPTED_MESSAGE = "The analysis was interrupted (the server restarted). Please try again."


class JobGone(Exception):
    """The job row no longer exists (its chat was deleted); stop quietly."""


class JobError(Exception):
    """An expected, explainable failure (e.g. not enough evidence). ``message`` is user-safe."""

    def __init__(self, category: str, message: str) -> None:
        super().__init__(category)
        self.category = category
        self.message = message


@dataclass(frozen=True)
class JobInfo:
    id: str
    chat_id: str
    kind: str
    params: dict[str, Any]


class JobContext:
    def __init__(self, db: Database, job: JobInfo) -> None:
        self.db = db
        self.job = job

    async def progress(self, done: int, total: int, label: str) -> None:
        await self._update(progress_done=done, progress_total=total, step_label=label[:200])

    async def label(self, label: str) -> None:
        await self._update(step_label=label[:200])

    async def _update(self, **values: object) -> None:
        def write() -> int:
            with self.db.session_factory() as session:
                result = session.execute(update(Job).where(Job.id == self.job.id).values(**values))
                session.commit()
                return int(result.rowcount or 0)  # type: ignore[attr-defined]

        if await asyncio.to_thread(write) == 0:
            raise JobGone(self.job.id)


Handler = Callable[[JobContext], Awaitable[str | None]]


class JobRunner:
    def __init__(
        self, db: Database, handlers: dict[str, Handler], *, idle_poll_s: float = 5.0
    ) -> None:
        self._db = db
        self._handlers = handlers
        self._idle_poll_s = idle_poll_s
        self._wake: asyncio.Event | None = None
        self._task: asyncio.Task[None] | None = None

    async def start(self) -> None:
        # Created here, not in __init__, so the event belongs to the running loop (the app's
        # lifespan may run more than once, e.g. in tests).
        self._wake = asyncio.Event()
        await asyncio.to_thread(self._fail_interrupted)
        self._task = asyncio.create_task(self._loop(), name="job-runner")

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task

    def wake(self) -> None:
        """Ask the loop to look for queued jobs now. Safe to call from request threads."""
        if self._wake is not None and self._task is not None:
            self._task.get_loop().call_soon_threadsafe(self._wake.set)

    async def run_pending(self) -> int:
        """Run queued jobs until none are left (used by tests and the loop)."""
        ran = 0
        while (job := await asyncio.to_thread(self._claim_next)) is not None:
            await self._run(job)
            ran += 1
        return ran

    # -- internals ------------------------------------------------------------------------

    async def _loop(self) -> None:
        while True:
            try:
                await self.run_pending()
            except Exception as exc:  # keep the runner alive whatever happens
                logger.error("job loop error", extra=log_fields(exc_type=type(exc).__name__))
            wake = self._wake
            if wake is None:
                return
            wake.clear()
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(wake.wait(), timeout=self._idle_poll_s)

    def _fail_interrupted(self) -> None:
        with self._db.session_factory() as session:
            result = session.execute(
                update(Job)
                .where(Job.status == RUNNING)
                .values(
                    status=FAILED,
                    error_category=INTERRUPTED,
                    error_message=_INTERRUPTED_MESSAGE,
                    finished_at=utcnow(),
                )
            )
            session.commit()
            count = int(result.rowcount or 0)  # type: ignore[attr-defined]
        if count:
            logger.warning("jobs interrupted by restart", extra=log_fields(count=count))

    def _claim_next(self) -> JobInfo | None:
        with self._db.session_factory() as session:
            job = session.scalar(
                select(Job).where(Job.status == QUEUED).order_by(Job.created_at).limit(1)
            )
            if job is None:
                return None
            job.status = RUNNING
            job.started_at = utcnow()
            job.step_label = "Starting"
            session.commit()
            return JobInfo(job.id, job.chat_id, job.kind, dict(job.params or {}))

    async def _run(self, job: JobInfo) -> None:
        handler = self._handlers.get(job.kind)
        started = asyncio.get_running_loop().time()
        outcome: dict[str, object]
        try:
            if handler is None:
                raise RuntimeError(f"no handler for job kind {job.kind}")
            artifact_id = await handler(JobContext(self._db, job))
            outcome = {
                "status": SUCCEEDED,
                "artifact_id": artifact_id,
                "step_label": "Done",
            }
        except JobGone:
            logger.info("job dropped (chat deleted)", extra=log_fields(job_id=job.id))
            return
        except JobError as exc:
            outcome = {
                "status": FAILED,
                "error_category": exc.category,
                "error_message": exc.message,
            }
        except AIError as exc:
            outcome = {
                "status": FAILED,
                "error_category": exc.category.value,
                "error_message": exc.user_message,
            }
        except Exception as exc:
            logger.error(
                "job crashed",
                extra=log_fields(job_id=job.id, kind=job.kind, exc_type=type(exc).__name__),
            )
            outcome = {
                "status": FAILED,
                "error_category": INTERNAL,
                "error_message": _INTERNAL_MESSAGE,
            }
        outcome["finished_at"] = utcnow()

        def finish() -> None:
            with self._db.session_factory() as session:
                session.execute(update(Job).where(Job.id == job.id).values(**outcome))
                session.commit()

        await asyncio.to_thread(finish)
        logger.info(
            "job finished",
            extra=log_fields(
                job_id=job.id,
                kind=job.kind,
                status=outcome["status"],
                error_category=outcome.get("error_category"),
                duration_ms=int((asyncio.get_running_loop().time() - started) * 1000),
            ),
        )
