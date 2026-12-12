"""Phase 5 — individual analysis as background jobs.

``participant_profile`` job, each step cached on its own (so a retry, a config change or a roast
regeneration only reruns what changed):

1. Behaviour (stage 2): the subject's messages plus neighbours, chunked; per-part extraction,
   merge when needed; IDs validated; one-day "recurring" claims downgraded in Python.
2. Verification (stage 6): a separate QA call reviews every observation against its cited
   messages; unsupported, contradicted, duplicate and inappropriate ones are dropped, weak ones
   kept and labelled.
3. Personality synthesis (stage 3) from verified observations + measured statistics; claims cite
   observation IDs; numbers only via placeholders filled by Python.
4. Character matches (stage 5) from the curated catalogue, validated in Python.
5. Roasts (stage 5) + their own QA pass and a deterministic safety filter.

``participant_roasts`` job reruns step 5 only (new variant), reusing everything else.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable, Coroutine
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel
from sqlalchemy import select

from app.ai.errors import AIError, AIErrorCategory
from app.ai.provider import LLMProvider
from app.ai.serialize import PromptMessage, serialise_chat
from app.ai.types import StructuredRequest
from app.analytics.models import ChatAnalytics
from app.catalog import load_catalog
from app.core.config import Settings
from app.db.models import Artifact, Chat
from app.db.session import Database
from app.jobs.runner import JobContext, JobError
from app.pipeline import intelligence
from app.pipeline.chunking import Chunk, chunk_messages
from app.pipeline.profile_checks import (
    MIN_TEXT_MESSAGES,
    adjust_frequency,
    participant_view,
    text_message_count,
    validate_matches,
    validate_observations,
    validate_profile,
    validate_qa,
    validate_roasts,
)
from app.pipeline.profile_config import (
    DEPTH_INSTRUCTIONS,
    MATCHING_INSTRUCTIONS,
    ROAST_INSTRUCTIONS,
    TONE_INSTRUCTIONS,
    AnalysisConfig,
    matches_hash,
    profile_hash,
    roasts_hash,
)
from app.pipeline.profile_schema import (
    DROPPED_OBSERVATION_VERDICTS,
    DROPPED_ROAST_VERDICTS,
    PROFILE_SCHEMA_VERSION,
    BehaviourExtraction,
    CharacterMatches,
    PersonalityProfile,
    QAReport,
    RoastSet,
)
from app.pipeline.stat_text import describe_stats, fill, stat_values
from app.pipeline.variety import (
    archetype_problems,
    available_characters,
    character_problems,
    character_usage,
    used_up_words,
)
from app.prompts.registry import load_prompt
from app.services.analytics import get_or_compute_analytics
from app.services.artifacts import ArtifactKey, find_artifact, save_artifact
from app.services.chat_data import ChatData, load_chat_data

PROFILE_JOB = "participant_profile"
ROASTS_JOB = "participant_roasts"
OBSERVATIONS_KIND = "observations"
BEHAVIOUR_PART_KIND = "behaviour_part"
PROFILE_KIND = "personality_profile"
MATCHES_KIND = "character_matches"
ROASTS_KIND = "roasts"

_TEMPERATURE = 0.4
_ROAST_TEMPERATURE = 0.9
OnRetry = Callable[[AIError, float], Awaitable[None]]


@dataclass(frozen=True)
class ProfileSettings:
    model: str
    max_chunk_tokens: int
    overlap_messages: int

    @classmethod
    def from_settings(cls, settings: Settings) -> ProfileSettings:
        return cls(
            model=settings.gemini_text_model,
            max_chunk_tokens=settings.intelligence_chunk_tokens,
            overlap_messages=settings.intelligence_overlap_messages,
        )


def _v(name: str) -> str:
    prompt = load_prompt(name)
    return f"{prompt.name}_v{prompt.version}"


# --- cache keys ------------------------------------------------------------------------------


def observations_key(s: ProfileSettings, pid: str) -> ArtifactKey:
    return ArtifactKey(
        kind=OBSERVATIONS_KIND,
        subject=pid,
        prompt_version=f"{_v('behaviour')}+{_v('behaviour_merge')}+{_v('claim_qa')}",
        schema_version=PROFILE_SCHEMA_VERSION,
        model_id=s.model,
        config_hash=f"chunk{s.max_chunk_tokens}-ov{s.overlap_messages}",
    )


def _part_key(s: ProfileSettings, pid: str, chunk: Chunk) -> ArtifactKey:
    return ArtifactKey(
        kind=BEHAVIOUR_PART_KIND,
        subject=f"{pid}:part:{chunk.first_id}-{chunk.last_id}:ctx{len(chunk.context)}",
        prompt_version=_v("behaviour"),
        schema_version=PROFILE_SCHEMA_VERSION,
        model_id=s.model,
    )


def profile_key(s: ProfileSettings, pid: str, config: AnalysisConfig) -> ArtifactKey:
    return ArtifactKey(
        kind=PROFILE_KIND,
        subject=pid,
        prompt_version=_v("personality"),
        schema_version=PROFILE_SCHEMA_VERSION,
        model_id=s.model,
        config_hash=profile_hash(config),
    )


def matches_key(s: ProfileSettings, pid: str, config: AnalysisConfig) -> ArtifactKey:
    return ArtifactKey(
        kind=MATCHES_KIND,
        subject=pid,
        prompt_version=f"{_v('character_match')}+{load_catalog().version}",
        schema_version=PROFILE_SCHEMA_VERSION,
        model_id=s.model,
        config_hash=matches_hash(config),
    )


def roasts_key(s: ProfileSettings, pid: str, config: AnalysisConfig, variant: int) -> ArtifactKey:
    return ArtifactKey(
        kind=ROASTS_KIND,
        subject=pid,
        prompt_version=f"{_v('roasts')}+{_v('claim_qa')}",
        schema_version=PROFILE_SCHEMA_VERSION,
        model_id=s.model,
        config_hash=roasts_hash(config, variant),
    )


def _json(value: object) -> str:
    """JSON for prompt blocks; '<' escaped so data can never close a tag."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


@dataclass
class _Inputs:
    data: ChatData
    analytics: ChatAnalytics
    chat_map: dict[str, Any]


class ProfileStage:
    def __init__(self, db: Database, provider: LLMProvider | None, s: ProfileSettings) -> None:
        self._db = db
        self._provider = provider
        self._s = s
        self._map_settings = intelligence.IntelligenceConfig(
            model=s.model, max_chunk_tokens=s.max_chunk_tokens, overlap_messages=s.overlap_messages
        )

    # --- job entry points --------------------------------------------------------------------

    async def run_profile(self, ctx: JobContext) -> str:
        pid, config = self._params(ctx)
        await ctx.progress(0, 6, "Reading the chat")
        inputs = await self._load(ctx.job.chat_id, pid)
        on_retry = _retry_labeller(ctx)
        observations = await self._observations(ctx, inputs, pid, on_retry)
        await ctx.progress(3, 6, "Writing the personality profile")
        profile = await self._profile(ctx, inputs, pid, config, observations, on_retry)
        # Matches and roasts both build on the profile, not on each other: run them together.
        await ctx.progress(4, 6, "Finding fictional matches and writing the roasts")
        _, roasts_id = await _together(
            self._matches(ctx, inputs, pid, config, observations, profile, on_retry),
            self._roasts(ctx, inputs, pid, config, observations, profile, 0, on_retry),
        )
        await ctx.progress(6, 6, "Done")
        return roasts_id

    async def run_roasts(self, ctx: JobContext) -> str:
        pid, config = self._params(ctx)
        variant = int(ctx.job.params.get("variant", 0))
        await ctx.progress(0, 2, "Reading the profile")
        inputs = await self._load(ctx.job.chat_id, pid)
        observations = await self._cached(ctx.job.chat_id, observations_key(self._s, pid))
        profile = await self._cached(ctx.job.chat_id, profile_key(self._s, pid, config))
        if observations is None or profile is None:
            raise JobError("profile_missing", "Build this person's profile before new roasts.")
        await ctx.progress(1, 2, "Writing new roasts")
        artifact_id = await self._roasts(
            ctx,
            inputs,
            pid,
            config,
            observations["observations"],
            fill(profile["profile"], stat_values(inputs.analytics, pid)),
            variant,
            _retry_labeller(ctx),
        )
        await ctx.progress(2, 2, "Done")
        return artifact_id

    # --- steps -------------------------------------------------------------------------------

    async def _observations(
        self, ctx: JobContext, inputs: _Inputs, pid: str, on_retry: OnRetry
    ) -> list[dict[str, Any]]:
        key = observations_key(self._s, pid)
        hit = await self._cached(inputs.data.chat_id, key)
        if hit is not None:
            return list(hit["observations"])
        provider = self._need_provider()
        data = inputs.data
        name = data.participants[pid]
        view = participant_view(data.messages, pid)
        authors = {m.id: m.participant_id for m in data.messages}
        sent_on = {m.id: m.sent_at.date() for m in data.messages}
        chunks = chunk_messages(
            view, max_tokens=self._s.max_chunk_tokens, overlap=self._s.overlap_messages
        )
        parts: list[dict[str, Any]] = []
        for chunk in chunks:
            label = (
                f"Observing how {name} communicates"
                if len(chunks) == 1
                else f"Observing {name}: part {chunk.index + 1} of {len(chunks)}"
            )
            await ctx.progress(1, 6, label)
            parts.append(
                await self._behaviour_part(
                    provider, ctx, inputs, pid, chunk, len(chunks), authors, on_retry
                )
            )

        if len(parts) == 1:
            extraction = BehaviourExtraction.model_validate(parts[0])
        else:
            await ctx.progress(1, 6, f"Combining what was observed about {name}")
            prompt = load_prompt("behaviour_merge")
            view_ids = {m.id for m in view}
            extraction = await self._call(
                provider,
                ctx,
                task="behaviour_merge",
                prompt=prompt,
                schema=BehaviourExtraction,
                values={
                    "name": name,
                    "participant_id": pid,
                    "part_count": str(len(parts)),
                    "chat_type": data.chat_type,
                    "parts": _json([{"part": i + 1, "result": p} for i, p in enumerate(parts)]),
                },
                checks=lambda r: validate_observations(r, view_ids, authors, pid),
                on_retry=on_retry,
            )

        observations, adjustments = adjust_frequency(extraction.observations, sent_on, authors, pid)
        if not observations:
            raise JobError(
                "insufficient_evidence",
                f"There wasn't enough distinctive behaviour from {name} to build a profile.",
            )

        await ctx.progress(2, 6, "Checking every observation against the messages")
        by_id = {m.id: m for m in data.messages}
        items = [
            {"id": o.id, "text": f"{o.title}: {o.observation}", "message_ids": o.message_ids}
            for o in observations
        ]
        cited = sorted({m for o in observations for m in o.message_ids}, key=lambda i: int(i[1:]))
        report = await self._qa(
            provider,
            ctx,
            inputs,
            pid,
            "behavioural observations",
            items,
            [by_id[m] for m in cited if m in by_id],
            on_retry,
        )
        verdicts = {v.id: v for v in report.verdicts}
        kept: list[dict[str, Any]] = []
        dropped: dict[str, int] = {}
        for obs in observations:
            verdict = verdicts[obs.id]
            if verdict.verdict in DROPPED_OBSERVATION_VERDICTS:
                dropped[verdict.verdict] = dropped.get(verdict.verdict, 0) + 1
                continue
            kept.append(
                {
                    **obs.model_dump(mode="json"),
                    "verdict": verdict.verdict,
                    "qa_reason": verdict.reason,
                }
            )
        if not kept:
            raise JobError(
                "insufficient_evidence",
                f"None of the observations about {name} held up when checked against the "
                "messages, so no profile was written.",
            )
        payload: dict[str, object] = {
            "observations": kept,
            "dropped": dropped,
            "adjustments": adjustments,
            "uncertainties": extraction.uncertainties,
            "parts": len(chunks),
        }
        await self._store(data.chat_id, key, payload)
        return kept

    async def _behaviour_part(
        self,
        provider: LLMProvider,
        ctx: JobContext,
        inputs: _Inputs,
        pid: str,
        chunk: Chunk,
        part_count: int,
        authors: dict[str, str | None],
        on_retry: OnRetry,
    ) -> dict[str, Any]:
        key = _part_key(self._s, pid, chunk)
        hit = await self._cached(inputs.data.chat_id, key)
        if hit is not None:
            return dict(hit["result"])
        data = inputs.data
        visible = {m.id for m in chunk.context} | {m.id for m in chunk.messages}
        result = await self._call(
            provider,
            ctx,
            task="behaviour_part",
            prompt=load_prompt("behaviour"),
            schema=BehaviourExtraction,
            values={
                "name": data.participants[pid],
                "participant_id": pid,
                "part_number": str(chunk.index + 1),
                "part_count": str(part_count),
                "chat_type": data.chat_type,
                "date_range": intelligence._date_range(chunk.messages),
                "chat_map": _json(inputs.chat_map),
                "chat_data": serialise_chat(data.participants, chunk.messages, chunk.context),
            },
            checks=lambda r: validate_observations(r, visible, authors, pid),
            on_retry=on_retry,
        )
        payload = result.model_dump(mode="json")
        await self._store(data.chat_id, key, {"result": payload})
        return payload

    async def _profile(
        self,
        ctx: JobContext,
        inputs: _Inputs,
        pid: str,
        config: AnalysisConfig,
        observations: list[dict[str, Any]],
        on_retry: OnRetry,
    ) -> dict[str, Any]:
        key = profile_key(self._s, pid, config)
        stats = stat_values(inputs.analytics, pid)
        hit = await self._cached(inputs.data.chat_id, key)
        if hit is not None:
            return dict(fill(hit["profile"], stats))
        data = inputs.data
        obs_ids = {o["id"] for o in observations}
        others = await self._others(data.chat_id, key, pid)
        used_up = used_up_words(
            [str(d["profile"]["archetype"]) for d in versions] for versions in others.values()
        )
        profile = await self._call(
            self._need_provider(),
            ctx,
            task="personality",
            prompt=load_prompt("personality"),
            schema=PersonalityProfile,
            values={
                "name": data.participants[pid],
                "participant_id": pid,
                "chat_type": data.chat_type,
                "people_count": str(len(data.participants)),
                "tone_instruction": TONE_INSTRUCTIONS[config.tone],
                "depth_instruction": DEPTH_INSTRUCTIONS[config.depth],
                "statistics": describe_stats(stats),
                "observations": _json(_obs_for_prompt(observations)),
                "used_words": _json(sorted(used_up)),
            },
            checks=lambda r: [
                *validate_profile(r, obs_ids, set(stats)),
                *archetype_problems(r.archetype, used_up),
            ],
            on_retry=on_retry,
        )
        # Stored with its {{placeholders}}: numbers are filled from current statistics whenever
        # the profile is read, so a statistics fix never leaves stale numbers in saved prose.
        raw = profile.model_dump(mode="json")
        await self._store(data.chat_id, key, {"profile": raw})
        return dict(fill(raw, stats))

    async def _matches(
        self,
        ctx: JobContext,
        inputs: _Inputs,
        pid: str,
        config: AnalysisConfig,
        observations: list[dict[str, Any]],
        profile: dict[str, Any],
        on_retry: OnRetry,
    ) -> None:
        key = matches_key(self._s, pid, config)
        if await self._cached(inputs.data.chat_id, key) is not None:
            return
        catalog = load_catalog()
        obs_ids = {o["id"] for o in observations}
        others = await self._others(inputs.data.chat_id, key, pid)
        usage = character_usage(
            [m["character_id"] for d in versions for m in d["result"]["matches"]]
            for versions in others.values()
        )
        offered = available_characters(catalog.characters, usage)
        offered_ids = {c.id for c in offered}
        result = await self._call(
            self._need_provider(),
            ctx,
            task="character_match",
            prompt=load_prompt("character_match"),
            schema=CharacterMatches,
            values={
                "name": inputs.data.participants[pid],
                "participant_id": pid,
                "matching_instruction": MATCHING_INSTRUCTIONS[config.character_matching],
                "profile_summary": _json(_profile_summary(profile)),
                "observations": _json(_obs_for_prompt(observations)),
                "catalogue": _json([c.model_dump() for c in offered]),
            },
            checks=lambda r: [
                *validate_matches(r, obs_ids, catalog),
                *character_problems([m.character_id for m in r.matches], offered_ids),
            ],
            on_retry=on_retry,
        )
        await self._store(inputs.data.chat_id, key, {"result": result.model_dump(mode="json")})

    async def _roasts(
        self,
        ctx: JobContext,
        inputs: _Inputs,
        pid: str,
        config: AnalysisConfig,
        observations: list[dict[str, Any]],
        profile: dict[str, Any],
        variant: int,
        on_retry: OnRetry,
    ) -> str:
        key = roasts_key(self._s, pid, config, variant)
        chat_id = inputs.data.chat_id
        existing = await self._cached_id(chat_id, key)
        if existing is not None:
            return existing
        provider = self._need_provider()
        obs_ids = {o["id"] for o in observations}
        roasts = await self._call(
            provider,
            ctx,
            task="roasts",
            prompt=load_prompt("roasts"),
            schema=RoastSet,
            values={
                "name": inputs.data.participants[pid],
                "participant_id": pid,
                "variant": str(variant),
                "roast_instruction": ROAST_INSTRUCTIONS[config.roast],
                "tone_instruction": TONE_INSTRUCTIONS[config.tone],
                "profile_summary": _json(_profile_summary(profile)),
                "observations": _json(_obs_for_prompt(observations)),
            },
            checks=lambda r: validate_roasts(r, obs_ids),
            on_retry=on_retry,
            temperature=_ROAST_TEMPERATURE,
        )
        kept: list[dict[str, Any]] = []
        dropped: dict[str, int] = {}
        if roasts.roasts:
            await ctx.label("Checking the roasts are fair and on-target")
            evidence = {o["id"]: o["message_ids"] for o in observations}
            items = [
                {
                    "id": r.id,
                    "text": r.text,
                    "message_ids": sorted(
                        {m for o in r.observation_ids for m in evidence.get(o, [])},
                        key=lambda i: int(i[1:]),
                    ),
                }
                for r in roasts.roasts
            ]
            by_id = {m.id: m for m in inputs.data.messages}
            cited = sorted(
                {m for item in items for m in item["message_ids"]}, key=lambda i: int(i[1:])
            )
            report = await self._qa(
                provider,
                ctx,
                inputs,
                pid,
                "roasts",
                items,
                [by_id[m] for m in cited if m in by_id],
                on_retry,
            )
            verdicts = {v.id: v.verdict for v in report.verdicts}
            for roast in roasts.roasts:
                verdict = verdicts[roast.id]
                if verdict in DROPPED_ROAST_VERDICTS:
                    dropped[verdict] = dropped.get(verdict, 0) + 1
                else:
                    kept.append(roast.model_dump(mode="json"))
        payload: dict[str, object] = {"roasts": kept, "dropped": dropped, "variant": variant}
        return await self._store(chat_id, key, payload)

    async def _qa(
        self,
        provider: LLMProvider,
        ctx: JobContext,
        inputs: _Inputs,
        pid: str,
        item_kind: str,
        items: list[dict[str, Any]],
        cited: list[PromptMessage],
        on_retry: OnRetry,
    ) -> QAReport:
        expected = [str(item["id"]) for item in items]
        return await self._call(
            provider,
            ctx,
            task=f"qa_{item_kind.split()[-1]}",
            prompt=load_prompt("claim_qa"),
            schema=QAReport,
            values={
                "name": inputs.data.participants[pid],
                "participant_id": pid,
                "item_kind": item_kind,
                "items": _json(items),
                "chat_data": serialise_chat(inputs.data.participants, cited),
            },
            checks=lambda r: validate_qa(r, expected),
            on_retry=on_retry,
            temperature=0.0,
        )

    # --- plumbing ----------------------------------------------------------------------------

    def _need_provider(self) -> LLMProvider:
        if self._provider is None:
            raise AIError(AIErrorCategory.NOT_CONFIGURED)
        return self._provider

    @staticmethod
    def _params(ctx: JobContext) -> tuple[str, AnalysisConfig]:
        return str(ctx.job.params["participant_id"]), AnalysisConfig.model_validate(
            ctx.job.params.get("config", {})
        )

    async def _call[T: BaseModel](
        self,
        provider: LLMProvider,
        ctx: JobContext,
        *,
        task: str,
        prompt: Any,
        schema: type[T],
        values: dict[str, str],
        checks: Callable[[T], list[str]],
        on_retry: OnRetry,
        temperature: float = _TEMPERATURE,
    ) -> T:
        request: StructuredRequest[T] = StructuredRequest(
            task=task,
            prompt_name=prompt.name,
            prompt_version=prompt.version,
            system=prompt.system,
            user=prompt.render(**values),
            schema=schema,
            model=self._s.model,
            temperature=temperature,
            extra_checks=checks,
            on_retry=on_retry,
            job_id=ctx.job.id,
        )
        return (await provider.generate_structured(request)).value

    async def _load(self, chat_id: str, pid: str) -> _Inputs:
        map_key = intelligence.final_key(self._map_settings)

        def load() -> _Inputs:
            with self._db.session_factory() as session:
                chat = session.get(Chat, chat_id)
                if chat is None:
                    raise JobError("not_found", "This chat no longer exists.")
                data = load_chat_data(session, chat)
                if pid not in data.participants:
                    raise JobError("not_found", "This person isn't in the chat.")
                if text_message_count(data.messages, pid) < MIN_TEXT_MESSAGES:
                    raise JobError(
                        "insufficient_data", insufficient_message(data.participants[pid])
                    )
                chat_map = find_artifact(session, chat_id, map_key)
                if chat_map is None:
                    raise JobError("map_required", MAP_REQUIRED)
                return _Inputs(
                    data=data,
                    analytics=get_or_compute_analytics(session, chat),
                    chat_map=_map_background(chat_map.data["result"]),  # type: ignore[arg-type]
                )

        return await asyncio.to_thread(load)

    async def _cached(self, chat_id: str, key: ArtifactKey) -> dict[str, Any] | None:
        def read() -> dict[str, Any] | None:
            with self._db.session_factory() as session:
                found = find_artifact(session, chat_id, key)
                return dict(found.data) if found else None

        return await asyncio.to_thread(read)

    async def _cached_id(self, chat_id: str, key: ArtifactKey) -> str | None:
        def read() -> str | None:
            with self._db.session_factory() as session:
                found = find_artifact(session, chat_id, key)
                return found.id if found else None

        return await asyncio.to_thread(read)

    async def _others(
        self, chat_id: str, key: ArtifactKey, pid: str
    ) -> dict[str, list[dict[str, Any]]]:
        """The same kind of result for each other person in this chat (one person can have
        several, one per setting), from the current prompt, schema and model: older generations
        are no longer shown, so they don't count."""

        def read() -> dict[str, list[dict[str, Any]]]:
            with self._db.session_factory() as session:
                rows = session.scalars(
                    select(Artifact).where(
                        Artifact.chat_id == chat_id,
                        Artifact.kind == key.kind,
                        Artifact.prompt_version == key.prompt_version,
                        Artifact.schema_version == key.schema_version,
                        Artifact.model_id == key.model_id,
                        Artifact.subject != pid,
                    )
                )
                by_person: dict[str, list[dict[str, Any]]] = {}
                for row in rows:
                    by_person.setdefault(row.subject, []).append(dict(row.data))
                return by_person

        return await asyncio.to_thread(read)

    async def _store(self, chat_id: str, key: ArtifactKey, payload: dict[str, object]) -> str:
        def write() -> str:
            with self._db.session_factory() as session:
                return save_artifact(session, chat_id, key, payload).id

        return await asyncio.to_thread(write)


MAP_REQUIRED = "Build the conversation map first: personality profiles build on it."


def insufficient_message(name: str) -> str:
    return (
        f"{name} has fewer than {MIN_TEXT_MESSAGES} text messages in this chat, which isn't "
        "enough to describe their behaviour honestly."
    )


async def _together[A, B](
    first: Coroutine[Any, Any, A], second: Coroutine[Any, Any, B]
) -> tuple[A, B]:
    """Run two steps concurrently. If one fails the other is cancelled, and the original error
    (not an ``ExceptionGroup``) reaches the job runner so its category and message survive."""
    try:
        async with asyncio.TaskGroup() as group:
            a = group.create_task(first)
            b = group.create_task(second)
    except BaseExceptionGroup as errors:
        leaf: BaseException = errors
        while isinstance(leaf, BaseExceptionGroup):
            leaf = leaf.exceptions[0]
        raise leaf from None
    return a.result(), b.result()


def _retry_labeller(ctx: JobContext) -> OnRetry:
    async def on_retry(error: AIError, delay: float) -> None:
        reason = (
            "Gemini's free-tier rate limit was reached"
            if error.category is AIErrorCategory.RATE_LIMITED
            else "Gemini had a temporary problem"
        )
        await ctx.label(f"{reason}. Retrying in {max(1, round(delay))} s")

    return on_retry


def _map_background(result: dict[str, Any]) -> dict[str, Any]:
    """Compact stage-1 context for later prompts: no message IDs, so it can't be cited."""
    return {
        "overview": result.get("overview", ""),
        "topics": [t.get("label") for t in result.get("topics", [])],
        "running_jokes": [
            {"title": j.get("title"), "description": j.get("description")}
            for j in result.get("running_jokes", [])
        ],
        "nicknames": [
            {"nickname": n.get("nickname"), "for": n.get("participant_id")}
            for n in result.get("nicknames", [])
        ],
        "references": [r.get("name") for r in result.get("references", [])],
    }


def _obs_for_prompt(observations: list[dict[str, Any]]) -> list[dict[str, Any]]:
    fields = (
        "id",
        "category",
        "title",
        "observation",
        "explanation",
        "context",
        "frequency",
        "evidence_strength",
        "confidence",
        "alternative_interpretation",
        "verdict",
    )
    return [{f: o[f] for f in fields if f in o} for o in observations]


def _profile_summary(profile: dict[str, Any]) -> dict[str, Any]:
    return {
        "archetype": profile.get("archetype"),
        "signature_sentence": profile.get("signature_sentence"),
        "signature_traits": [t.get("name") for t in profile.get("signature_traits", [])],
        "group_role": (profile.get("group_role") or {}).get("text"),
    }
