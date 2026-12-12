"""Persist AI call telemetry (counts, timings, categories — never content)."""

from __future__ import annotations

import asyncio

from sqlalchemy import func, select

from app.ai.pricing import estimate_cost_usd
from app.ai.types import CallRecord, CallRecorder
from app.core.config import Settings
from app.db.models import AICall
from app.db.session import Database


def make_db_recorder(db: Database, settings: Settings) -> CallRecorder:
    def _write(record: CallRecord) -> None:
        with db.session_factory() as session:
            session.add(
                AICall(
                    job_id=record.job_id,
                    task=record.task,
                    model_id=record.model,
                    prompt_name=record.prompt_name,
                    prompt_version=record.prompt_version,
                    attempt=record.attempt,
                    status=record.status,
                    error_category=record.error_category.value if record.error_category else None,
                    input_tokens=record.usage.input_tokens,
                    output_tokens=record.usage.output_tokens,
                    thinking_tokens=record.usage.thinking_tokens,
                    latency_ms=record.latency_ms,
                    cost_estimate_usd=estimate_cost_usd(
                        tier=settings.gemini_tier,
                        model=record.model,
                        usage=record.usage,
                        prices=settings.gemini_pricing_json,
                    ),
                )
            )
            session.commit()

    async def record(record: CallRecord) -> None:
        await asyncio.to_thread(_write, record)

    return record


def usage_totals(db: Database) -> dict[str, int]:
    with db.session_factory() as session:
        row = session.execute(
            select(
                func.count(AICall.id),
                func.coalesce(func.sum(AICall.input_tokens), 0),
                func.coalesce(func.sum(AICall.output_tokens + AICall.thinking_tokens), 0),
            )
        ).one()
    return {"calls": int(row[0]), "input_tokens": int(row[1]), "output_tokens": int(row[2])}
