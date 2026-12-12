"""Annual Chat Wrapped: all numerical facts come from the deterministic analytics module."""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
from typing import Any

from app.ai.provider import LLMProvider
from app.ai.types import StructuredRequest
from app.analytics.compute import compute_analytics
from app.analytics.models import ANALYTICS_VERSION
from app.core.config import Settings
from app.db.models import Chat
from app.db.session import Database
from app.jobs.runner import JobContext, JobError
from app.pipeline.wrapped_schema import WrappedNarrative
from app.prompts.registry import load_prompt
from app.services.artifacts import ArtifactKey, replace_artifact, save_artifact
from app.services.chat_data import load_chat_data, to_analytics_messages

WRAPPED_JOB = "wrapped"
WRAPPED_KIND = "wrapped"
WRAPPED_SCHEMA = f"wrapped_schema_v1+{ANALYTICS_VERSION}"
_NUMBER_WORDS = re.compile(
    r"\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
    r"first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|once|twice|"
    r"dozen|hundred|thousand)\b|\d",
    re.IGNORECASE,
)


def validate_narrative(narrative: WrappedNarrative) -> list[str]:
    """Keep generated prose from introducing uncomputed numeric claims."""
    return (
        ["- narrative: remove numerals and number words; all statistics are rendered separately"]
        if any(_NUMBER_WORDS.search(value) for value in narrative.model_dump().values())
        else []
    )


def wrapped_key(model: str, year: int, participant_id: str | None) -> ArtifactKey:
    prompt = load_prompt("wrapped_narrative")
    scope = participant_id or "group"
    config = hashlib.sha256(f"{year}\0{scope}".encode()).hexdigest()
    return ArtifactKey(
        WRAPPED_KIND,
        f"{year}:{scope}",
        f"{prompt.name}_v{prompt.version}",
        WRAPPED_SCHEMA,
        model,
        config,
    )


class WrappedStage:
    def __init__(self, db: Database, provider: LLMProvider | None, settings: Settings) -> None:
        self.db, self.provider, self.settings = db, provider, settings

    async def run(self, ctx: JobContext) -> str:
        if self.provider is None:
            raise JobError("ai_unavailable", "AI narration isn't set up on this server yet.")
        try:
            year = int(ctx.job.params["year"])
            participant_id = ctx.job.params.get("participant_id")
            if participant_id is not None and not isinstance(participant_id, str):
                raise ValueError
            regenerate = ctx.job.params.get("regenerate") is True
        except (KeyError, TypeError, ValueError) as exc:
            raise JobError("invalid_config", "Choose a valid year and person.") from exc
        chat_id = ctx.job.chat_id

        def read() -> tuple[Any, dict[str, str]]:
            with self.db.session_factory() as session:
                chat = session.get(Chat, chat_id)
                if chat is None:
                    raise JobError("chat_missing", "This chat is no longer available.")
                data = load_chat_data(session, chat)
                if participant_id is not None and participant_id not in data.participants:
                    raise JobError("not_found", "That person isn't in this chat.")
                analytics_messages = to_analytics_messages(data)
                year_messages = [m for m in analytics_messages if m.sent_at.year == year]
                if participant_id:
                    year_messages = [m for m in year_messages if m.participant == participant_id]
                    people = [participant_id]
                else:
                    people = list(data.participants)
                facts = compute_analytics(year_messages, people)
                if facts.totals.participant_messages == 0:
                    raise JobError("no_data", "There are no participant messages in that year.")
                summary = {
                    "year": year,
                    "scope": "person" if participant_id else "group",
                    "messages": facts.totals.participant_messages,
                    "words": facts.totals.words,
                    "active_days": facts.totals.active_days,
                    "first_message_at": facts.totals.first_at.isoformat()
                    if facts.totals.first_at
                    else None,
                    "last_message_at": facts.totals.last_at.isoformat()
                    if facts.totals.last_at
                    else None,
                    "busiest_day": facts.busiest_day.model_dump(mode="json")
                    if facts.busiest_day
                    else None,
                    "top_emoji": [e.model_dump() for e in facts.top_emoji[:5]],
                    "signature_phrases": {
                        key: [p.model_dump() for p in value[:3]]
                        for key, value in facts.signature_phrases.items()
                    },
                    "by_month": [m.model_dump(mode="json") for m in facts.by_month],
                    "participants": [p.model_dump(mode="json") for p in facts.participants],
                }
                return summary, data.participants

        await ctx.progress(0, 2, "Measuring the year")
        facts, _ = await asyncio.to_thread(read)
        cues = {
            "signature_phrases": [
                phrase["phrase"]
                for phrases in facts["signature_phrases"].values()
                for phrase in phrases
            ],
            "emoji": [item["emoji"] for item in facts["top_emoji"]],
        }
        prompt = load_prompt("wrapped_narrative")
        narrative = await self.provider.generate_structured(
            StructuredRequest(
                task="wrapped_narrative",
                prompt_name=prompt.name,
                prompt_version=prompt.version,
                system=prompt.system,
                user=prompt.render(
                    facts=json.dumps(cues, ensure_ascii=False, separators=(",", ":"))
                ),
                schema=WrappedNarrative,
                model=self.settings.gemini_text_model,
                job_id=ctx.job.id,
                max_output_tokens=700,
                extra_checks=validate_narrative,
            )
        )
        await ctx.progress(1, 2, "Writing the recap")
        key = wrapped_key(self.settings.gemini_text_model, year, participant_id)

        def save() -> str:
            with self.db.session_factory() as session:
                if session.get(Chat, chat_id) is None:
                    raise JobError("chat_missing", "This chat is no longer available.")
                store = replace_artifact if regenerate else save_artifact
                artifact = store(
                    session,
                    chat_id,
                    key,
                    {"facts": facts, "narrative": narrative.value.model_dump(mode="json")},
                )
                return artifact.id

        result = await asyncio.to_thread(save)
        await ctx.progress(2, 2, "Wrapped ready")
        return result
