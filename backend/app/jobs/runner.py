"""A small persistent job runner.

- Jobs live in the ``jobs`` table, so status survives page reloads and server restarts.
- Up to ``concurrency`` jobs run at once (default 3), so one person's profile no longer waits
  behind another chat's universe. Jobs in the same chat that read each other's results take turns:
  one job per (chat, lane), where a lane is the job kind, except that profile and roast jobs share
  the "people" lane (each reads the labels already given to others in the chat). Per-minute rate
  limits are handled by the AI provider's backoff.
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


# Kinds that read each other's saved results within one chat (role variety across people).
_SHARED_LANES = {"participant_profile": "people", "participant_roasts": "people"}


def lane(chat_id: str, kind: str) -> tuple[str, str]:
    """Two jobs with the same lane never run at the same time."""
    return chat_id, _SHARED_LANES.get(kind, kind)


class JobRunner:
    def __init__(
        self,
        db: Database,
        handlers: dict[str, Handler],
        *,
        idle_poll_s: float = 5.0,
        concurrency: int = 3,
    ) -> None:
        self._db = db
        self._handlers = handlers
        self._idle_poll_s = idle_poll_s
        self._concurrency = max(1, concurrency)
        self._wake: asyncio.Event | None = None
        self._task: asyncio.Task[None] | None = None
        self._running: dict[str, tuple[str, str]] = {}  # job id -> lane
        self._workers: set[asyncio.Task[None]] = set()

    async def start(self) -> None:
        # Created here, not in __init__, so the event belongs to the running loop (the app's
        # lifespan may run more than once, e.g. in tests).
        self._wake = asyncio.Event()
        await asyncio.to_thread(self._fail_interrupted)
        self._task = asyncio.create_task(self._loop(), name="job-runner")

    async def stop(self) -> None:
        tasks = [t for t in [self._task, *self._workers] if t is not None]
        for task in tasks:
            task.cancel()
        for task in tasks:
            with contextlib.suppress(asyncio.CancelledError):
                await task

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

    async def _dispatch(self) -> None:
        """Start queued jobs while there are free slots and lanes."""
        while len(self._running) < self._concurrency:
            busy = set(self._running.values())
            job = await asyncio.to_thread(self._claim_next, busy)
            if job is None:
                return
            self._running[job.id] = lane(job.chat_id, job.kind)
            worker = asyncio.create_task(self._work(job), name=f"job-{job.id}")
            self._workers.add(worker)
            worker.add_done_callback(self._workers.discard)

    async def _work(self, job: JobInfo) -> None:
        try:
            await self._run(job)
        finally:
            self._running.pop(job.id, None)
            if self._wake is not None:
                self._wake.set()  # a slot or lane is free: look for the next job

    async def _loop(self) -> None:
        while True:
            try:
                await self._dispatch()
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

    def _claim_next(self, busy: set[tuple[str, str]] | None = None) -> JobInfo | None:
        """Oldest queued job whose lane is free (all lanes are free for ``run_pending``)."""
        with self._db.session_factory() as session:
            queued = session.scalars(
                select(Job).where(Job.status == QUEUED).order_by(Job.created_at)
            )
            job = next((j for j in queued if lane(j.chat_id, j.kind) not in (busy or set())), None)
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
