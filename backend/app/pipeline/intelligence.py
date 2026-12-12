"""Stage 1 — conversation intelligence, as a background job.

Flow: load chat → chunk → per-part extraction (each part cached, so a retry after a failure
never repays finished parts) → merge when there is more than one part → save the final artifact.
Every message and participant ID is validated against the database before anything is saved
(rule 4); invalid output gets one repair attempt inside the provider, then the job fails clearly.
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from typing import Any

from app.ai.errors import AIError, AIErrorCategory
from app.ai.evidence import citation_problems
from app.ai.provider import LLMProvider
from app.ai.serialize import PromptMessage, serialise_chat
from app.ai.types import StructuredRequest, StructuredResult
from app.core.config import Settings
from app.db.models import Chat
from app.db.session import Database
from app.jobs.runner import JobContext
from app.pipeline.chunking import Chunk, chunk_messages
from app.pipeline.intelligence_schema import (
    INTELLIGENCE_SCHEMA_VERSION,
    ConversationIntelligence,
    cited_message_ids,
    cited_participant_ids,
)
from app.prompts.registry import load_prompt
from app.services.artifacts import ArtifactKey, find_artifact, save_artifact
from app.services.chat_data import ChatData, load_chat_data

JOB_KIND = "conversation_intelligence"
FINAL_KIND = "conversation_intelligence"
PART_KIND = "conversation_intelligence_part"
_TEMPERATURE = 0.3


@dataclass(frozen=True)
class IntelligenceConfig:
    model: str
    max_chunk_tokens: int
    overlap_messages: int

    @classmethod
    def from_settings(cls, settings: Settings) -> IntelligenceConfig:
        return cls(
            model=settings.gemini_text_model,
            max_chunk_tokens=settings.intelligence_chunk_tokens,
            overlap_messages=settings.intelligence_overlap_messages,
        )


def _versions() -> tuple[str, str]:
    part = load_prompt("conversation_intelligence")
    merge = load_prompt("conversation_merge")
    return f"{part.name}_v{part.version}", f"{merge.name}_v{merge.version}"


def final_key(config: IntelligenceConfig) -> ArtifactKey:
    part_version, merge_version = _versions()
    return ArtifactKey(
        kind=FINAL_KIND,
        subject="chat",
        prompt_version=f"{part_version}+{merge_version}",
        schema_version=INTELLIGENCE_SCHEMA_VERSION,
        model_id=config.model,
        # Chunking changes what the model sees, so it is part of the key.
        config_hash=f"chunk{config.max_chunk_tokens}-ov{config.overlap_messages}",
    )


def _part_key(config: IntelligenceConfig, chunk: Chunk) -> ArtifactKey:
    part_version, _ = _versions()
    return ArtifactKey(
        kind=PART_KIND,
        subject=f"part:{chunk.first_id}-{chunk.last_id}:ctx{len(chunk.context)}",
        prompt_version=part_version,
        schema_version=INTELLIGENCE_SCHEMA_VERSION,
        model_id=config.model,
    )


def _date_range(messages: list[PromptMessage]) -> str:
    first, last = messages[0].sent_at, messages[-1].sent_at
    if first.date() == last.date():
        return first.strftime("%d %B %Y")
    return f"{first.strftime('%d %B %Y')} to {last.strftime('%d %B %Y')}"


def validate_intelligence(
    result: ConversationIntelligence, valid_ids: set[str], participants: set[str]
) -> list[str]:
    """Application-level checks, independent of the model (rule 4)."""
    problems = citation_problems("message_ids", cited_message_ids(result), valid_ids)
    unknown_people = sorted(set(cited_participant_ids(result)) - participants)
    if unknown_people:
        problems.append(f"- participant ids not in the participants legend: {unknown_people}")
    for i, period in enumerate(result.periods):
        start, end = int(period.start_message_id[1:]), int(period.end_message_id[1:])
        if start > end:
            problems.append(f"- periods.{i}: start_message_id comes after end_message_id")
    return problems


class IntelligenceStage:
    def __init__(
        self, db: Database, provider: LLMProvider | None, config: IntelligenceConfig
    ) -> None:
        self._db = db
        self._provider = provider
        self._config = config

    async def run(self, ctx: JobContext) -> str:
        if self._provider is None:
            raise AIError(AIErrorCategory.NOT_CONFIGURED)
        provider = self._provider
        key = final_key(self._config)
        chat_id = ctx.job.chat_id

        def load() -> tuple[ChatData, str | None]:
            with self._db.session_factory() as session:
                chat = session.get(Chat, chat_id)
                if chat is None:
                    raise AIError(AIErrorCategory.BAD_REQUEST, detail="chat missing")
                existing = find_artifact(session, chat_id, key)
                return load_chat_data(session, chat), existing.id if existing else None

        await ctx.progress(0, 1, "Reading the chat")
        data, existing_id = await asyncio.to_thread(load)
        if existing_id is not None:
            return existing_id
        if not any(m.participant_id for m in data.messages):
            raise AIError(AIErrorCategory.BAD_REQUEST, detail="no participant messages")

        chunks = chunk_messages(
            data.messages,
            max_tokens=self._config.max_chunk_tokens,
            overlap=self._config.overlap_messages,
        )
        merge_steps = 1 if len(chunks) > 1 else 0
        total = len(chunks) + merge_steps
        people = set(data.participants)

        async def on_retry(error: AIError, delay: float) -> None:
            reason = (
                "Gemini's free-tier rate limit was reached"
                if error.category is AIErrorCategory.RATE_LIMITED
                else "Gemini had a temporary problem"
            )
            await ctx.label(f"{reason}. Retrying in {max(1, round(delay))} s")

        parts: list[dict[str, Any]] = []
        for chunk in chunks:
            label = (
                "Mapping topics, jokes and moments"
                if len(chunks) == 1
                else f"Reading part {chunk.index + 1} of {len(chunks)}"
            )
            await ctx.progress(chunk.index, total, label)
            result = await self._part(
                provider, data, chunk, len(chunks), people, on_retry, ctx.job.id
            )
            parts.append(
                {
                    "part": chunk.index + 1,
                    "first_id": chunk.first_id,
                    "last_id": chunk.last_id,
                    "result": result,
                }
            )

        if len(chunks) == 1:
            final = ConversationIntelligence.model_validate(parts[0]["result"])
            model_version = None
        else:
            await ctx.progress(len(chunks), total, "Combining the parts into one picture")
            merged = await provider.generate_structured(
                self._merge_request(data, parts, people, on_retry, ctx.job.id)
            )
            final, model_version = merged.value, merged.model_version

        payload: dict[str, object] = {
            "result": final.model_dump(mode="json"),
            "parts": len(chunks),
            "model_version": model_version,
            "message_count": len(data.messages),
        }

        def store() -> str:
            with self._db.session_factory() as session:
                return save_artifact(session, chat_id, key, payload).id

        artifact_id = await asyncio.to_thread(store)
        await ctx.progress(total, total, "Done")
        return artifact_id

    async def _part(
        self,
        provider: LLMProvider,
        data: ChatData,
        chunk: Chunk,
        part_count: int,
        people: set[str],
        on_retry: Any,
        job_id: str,
    ) -> dict[str, Any]:
        key = _part_key(self._config, chunk)

        def cached() -> dict[str, Any] | None:
            with self._db.session_factory() as session:
                found = find_artifact(session, data.chat_id, key)
                return dict(found.data["result"]) if found else None  # type: ignore[call-overload]

        hit = await asyncio.to_thread(cached)
        if hit is not None:
            return hit

        prompt = load_prompt("conversation_intelligence")
        visible = {m.id for m in chunk.context} | {m.id for m in chunk.messages}
        request: StructuredRequest[ConversationIntelligence] = StructuredRequest(
            task="conversation_intelligence_part",
            prompt_name=prompt.name,
            prompt_version=prompt.version,
            system=prompt.system,
            user=prompt.render(
                part_number=str(chunk.index + 1),
                part_count=str(part_count),
                chat_type=data.chat_type,
                date_range=_date_range(chunk.messages),
                chat_data=serialise_chat(data.participants, chunk.messages, chunk.context),
            ),
            schema=ConversationIntelligence,
            model=self._config.model,
            temperature=_TEMPERATURE,
            extra_checks=lambda r: validate_intelligence(r, visible, people),
            on_retry=on_retry,
            job_id=job_id,
        )
        result: StructuredResult[ConversationIntelligence] = await provider.generate_structured(
            request
        )
        payload = result.value.model_dump(mode="json")

        def store() -> None:
            with self._db.session_factory() as session:
                save_artifact(
                    session,
                    data.chat_id,
                    key,
                    {"result": payload, "model_version": result.model_version},
                )

        await asyncio.to_thread(store)
        return payload

    def _merge_request(
        self,
        data: ChatData,
        parts: list[dict[str, Any]],
        people: set[str],
        on_retry: Any,
        job_id: str,
    ) -> StructuredRequest[ConversationIntelligence]:
        prompt = load_prompt("conversation_merge")
        all_ids = data.message_ids
        parts_json = json.dumps(parts, ensure_ascii=False, separators=(",", ":")).replace(
            "<", "\\u003c"
        )
        return StructuredRequest(
            task="conversation_intelligence_merge",
            prompt_name=prompt.name,
            prompt_version=prompt.version,
            system=prompt.system,
            user=prompt.render(
                part_count=str(len(parts)),
                chat_type=data.chat_type,
                date_range=_date_range(data.messages),
                participants=json.dumps(data.participants, ensure_ascii=False).replace(
                    "<", "\\u003c"
                ),
                parts=parts_json,
            ),
            schema=ConversationIntelligence,
            model=self._config.model,
            temperature=_TEMPERATURE,
            extra_checks=lambda r: validate_intelligence(r, all_ids, people),
            on_retry=on_retry,
            job_id=job_id,
        )
