"""Phase 7 comparative cast, storyline and compatibility generation."""

from __future__ import annotations

import asyncio
import json
import re
from collections.abc import Callable
from typing import Any, cast

from pydantic import ValidationError

from app.ai.provider import LLMProvider
from app.ai.serialize import PromptMessage, serialise_chat
from app.ai.types import StructuredRequest
from app.core.config import Settings
from app.db.models import Chat
from app.db.session import Database
from app.jobs.runner import JobContext, JobError
from app.pipeline import intelligence
from app.pipeline.group import group_key
from app.pipeline.group_schema import GroupAnalysis
from app.pipeline.group_schema import cited_ids as group_cited_ids
from app.pipeline.intelligence_schema import ConversationIntelligence, cited_message_ids
from app.pipeline.profile import ProfileSettings, observations_key
from app.pipeline.universe_schema import (
    UNIVERSE_SCHEMA_VERSION,
    CharacterAssignment,
    Compatibility,
    UniverseClaimQA,
    UniverseConfig,
    UniverseDraft,
    grounded_claims,
)
from app.prompts.registry import load_prompt
from app.services.artifacts import ArtifactKey, find_artifact, save_artifact
from app.services.chat_data import ChatData, load_chat_data

UNIVERSE_JOB = "universe_creation"
UNIVERSE_KIND = "universe_creation"
_DROPPED = {"UNSUPPORTED", "CONTRADICTED", "DUPLICATE", "INAPPROPRIATE"}
# Claims these shareable outputs must never make about real people. Everyday words that share a
# spelling are left alone ("status update", "crush the plan", "a couple of days"), because
# blocking them failed real universes; only the social, romantic or sensitive senses are matched.
_UNSAFE = re.compile(
    r"\b(popular|popularity|hierarchy|rank(?:ed|ing)?|social status|"
    r"(?:high|low|higher|lower)[- ]status|status symbol|romance|romantic|in love|dating|"
    r"(?:a|has|had|have|having|secret|their|his|her) crush|crush(?:es|ing)? on|"
    r"(?:a|the|as a|power) couple(?! (?:of|more)\b| \w+s\b)|couples|"
    r"diagnos(?:is|ed)|mental illness|disability|religion|caste|ethnicity|sexuality|"
    r"political view|medical condition|trauma|abuse|"
    r"body image)\b",
    re.I,
)
# A rejected character gets one fresh attempt at the whole cast before the job fails.
CREATION_ATTEMPTS = 2


def _json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def _unsafe_paths(value: Any, path: str = "draft") -> list[tuple[str, list[str]]]:
    if isinstance(value, dict):
        return [
            nested
            for key, child in value.items()
            for nested in _unsafe_paths(child, f"{path}.{key}")
        ]
    if isinstance(value, list):
        return [
            nested
            for index, child in enumerate(value)
            for nested in _unsafe_paths(child, f"{path}.{index}")
        ]
    if isinstance(value, str):
        words = sorted({match.group(0).lower() for match in _UNSAFE.finditer(value)})
        return [(path, words)] if words else []
    return []


def _prompt_version(name: str) -> str:
    prompt = load_prompt(name)
    return f"{prompt.name}_v{prompt.version}"


def universe_key(model: str, config: UniverseConfig) -> ArtifactKey:
    return ArtifactKey(
        UNIVERSE_KIND,
        "cast",
        f"{_prompt_version('universe_creation')}+{_prompt_version('universe_claim_qa')}",
        UNIVERSE_SCHEMA_VERSION,
        model,
        config.cache_hash,
    )


def _sample_messages(data: ChatData, limit_per_person: int = 4) -> list[PromptMessage]:
    by_person: dict[str, list[PromptMessage]] = {pid: [] for pid in data.participants}
    for message in data.messages:
        if message.participant_id in by_person and message.kind == "text" and message.text.strip():
            by_person[message.participant_id].append(message)
    chosen: list[PromptMessage] = []
    for messages in by_person.values():
        if len(messages) <= limit_per_person:
            chosen.extend(messages)
        else:
            indexes = {
                round(i * (len(messages) - 1) / (limit_per_person - 1))
                for i in range(limit_per_person)
            }
            chosen.extend(messages[i] for i in sorted(indexes))
    return sorted(chosen, key=lambda item: int(item.id[1:]))


MAX_CAST_FOR_FULL_SPOTLIGHT = 12
# Slightly below the targets in the prompt, so a close answer is not sent back.
STORY_MINIMUMS = {"setting": 350, "main_conflict": 300, "season_arc": 300, "finale": 300}
EPISODE_STORY_MINIMUM = 400


def validate_draft(
    draft: UniverseDraft, participant_ids: set[str], visible_message_ids: set[str]
) -> list[str]:
    issues: list[str] = []
    assigned = [item.participant_id for item in draft.cast]
    if len(assigned) != len(set(assigned)):
        issues.append("- cast: each participant must appear exactly once")
    if set(assigned) != participant_ids:
        issues.append("- cast: include every supplied participant exactly once")
    for character in draft.cast:
        if not set(character.message_ids).issubset(visible_message_ids):
            issues.append(
                f"- cast.{character.participant_id}: cites messages not supplied to the model"
            )
    kinds = [item.kind for item in draft.compatibility]
    if len(kinds) != len(set(kinds)):
        issues.append("- compatibility: category labels must be unique")
    if not set(kinds).issuperset(
        {"best_duo", "funniest_duo", "rival_duo", "best_team", "unlikely_alliance"}
    ):
        issues.append("- compatibility: include the five core categories")
    for compatibility in draft.compatibility:
        if len(compatibility.participant_ids) != len(set(compatibility.participant_ids)):
            issues.append("- compatibility: participant IDs within a group must be unique")
        if not set(compatibility.participant_ids).issubset(participant_ids):
            issues.append("- compatibility: references an unknown participant")
        if not set(compatibility.message_ids).issubset(visible_message_ids):
            issues.append("- compatibility: cites messages not supplied to the model")
    # Detail floors (v2): a thin answer gets one repair turn asking for more, so the season reads
    # like a show rather than a summary. Lengths are counted in Python, never trusted.
    for field, floor in STORY_MINIMUMS.items():
        if len(getattr(draft, field)) < floor:
            issues.append(f"- {field}: too short; write at least {floor} characters")
    for index, episode in enumerate(draft.episodes):
        if len(" ".join(episode.story)) < EPISODE_STORY_MINIMUM:
            issues.append(
                f"- episodes.{index}.story: too short; write at least "
                f"{EPISODE_STORY_MINIMUM} characters across its paragraphs"
            )
    spotlit: set[str] = set()
    for index, episode in enumerate(draft.episodes):
        if not set(episode.spotlight).issubset(participant_ids):
            issues.append(f"- episodes.{index}.spotlight: references an unknown participant")
        if len(episode.spotlight) != len(set(episode.spotlight)):
            issues.append(f"- episodes.{index}.spotlight: participant IDs must be unique")
        spotlit.update(episode.spotlight)
    # Every character gets an episode of their own when the cast is small enough to allow it.
    missing = participant_ids - spotlit
    if missing and len(participant_ids) <= MAX_CAST_FOR_FULL_SPOTLIGHT:
        issues.append(
            f"- episodes: give each cast member at least one spotlight; missing {sorted(missing)}"
        )
    # Name the matched words (from the fixed list above, never chat text) so the repair turn knows
    # exactly what to rewrite.
    for path, words in _unsafe_paths(draft.model_dump(mode="json")):
        issues.append(
            f"- {path}: contains language forbidden for these shareable fictional outputs "
            f"({', '.join(words)}); rephrase without these words"
        )
    return issues


def _claim_check(expected: set[str]) -> Callable[[UniverseClaimQA], list[str]]:
    def check(report: UniverseClaimQA) -> list[str]:
        actual = [item.id for item in report.verdicts]
        if len(actual) != len(expected) or set(actual) != expected:
            return ["- verdicts: return exactly one result for every supplied claim ID"]
        return []

    return check


def _filter(draft: UniverseDraft, verdicts: dict[str, Any]) -> UniverseDraft:
    cast_items: list[CharacterAssignment] = []
    for index, character in enumerate(draft.cast):
        verdict = verdicts[f"c{index}"]
        if verdict.verdict not in _DROPPED:
            cast_items.append(
                character.model_copy(
                    update={"qa_verdict": verdict.verdict, "qa_reason": verdict.reason}
                )
            )
    compat_items: list[Compatibility] = []
    for index, compatibility in enumerate(draft.compatibility):
        if f"u{index}" not in verdicts:
            continue
        verdict = verdicts[f"u{index}"]
        if verdict.verdict not in _DROPPED:
            compat_items.append(
                compatibility.model_copy(
                    update={"qa_verdict": verdict.verdict, "qa_reason": verdict.reason}
                )
            )
    if len(cast_items) != len(draft.cast):
        raise JobError(
            "insufficient_evidence", "Some character assignments did not pass evidence review."
        )
    # Compatibility kinds whose evidence fails review are left out rather than failing the whole
    # universe: insights are never forced (a chat with no rivalry has no rival duo). The UI names
    # the kinds the chat did not support.
    return draft.model_copy(update={"cast": cast_items, "compatibility": compat_items})


class UniverseStage:
    def __init__(self, db: Database, provider: LLMProvider | None, settings: Settings) -> None:
        self.db = db
        self.provider = provider
        self.settings = settings
        self.model = settings.gemini_text_model
        self.map_config = intelligence.IntelligenceConfig.from_settings(settings)
        self.profile_settings = ProfileSettings.from_settings(settings)

    async def run(self, ctx: JobContext) -> str:
        if self.provider is None:
            raise JobError("ai_unavailable", "AI analysis isn't set up on this server yet.")
        try:
            config = UniverseConfig.model_validate(ctx.job.params.get("config", {}))
        except ValidationError as exc:
            raise JobError("invalid_config", "Choose a valid universe and tone.") from exc
        data, mapping, group, observations = await self._inputs(ctx.job.chat_id)
        sample = _sample_messages(data)
        if not sample:
            raise JobError("insufficient_evidence", "This chat has no participant text to adapt.")
        participant_ids = set(data.participants)
        await ctx.progress(1, 4, "Choosing a coherent cast across the group")
        prompt = load_prompt("universe_creation")
        visible_ids = (
            {message.id for message in sample}
            | set(cited_message_ids(mapping))
            | set(group_cited_ids(group))
        )
        for items in observations.values():
            visible_ids.update(mid for item in items for mid in item.get("message_ids", []))
        reviewed: UniverseDraft | None = None
        for attempt in range(1, CREATION_ATTEMPTS + 1):
            if attempt > 1:
                await ctx.progress(1, 4, "Some characters didn't pass review; recasting once more")
            draft_result = await self.provider.generate_structured(
                StructuredRequest(
                    task="universe_creation",
                    prompt_name=prompt.name,
                    prompt_version=prompt.version,
                    system=prompt.system,
                    user=prompt.render(
                        universe=config.display_name,
                        tone=config.tone.replace("_", " "),
                        premise=config.custom_name if config.kind == "custom" else "None",
                        participants=_json(
                            {
                                pid: {
                                    "name": data.participants[pid],
                                    "verified_observations": observations.get(pid, []),
                                }
                                for pid in data.participants
                            }
                        ),
                        group=_json(group.model_dump(mode="json")),
                        conversation_map=_json(mapping.model_dump(mode="json")),
                        messages=serialise_chat(data.participants, sample),
                    ),
                    schema=UniverseDraft,
                    model=self.model,
                    job_id=ctx.job.id,
                    extra_checks=lambda draft: validate_draft(draft, participant_ids, visible_ids),
                )
            )
            await ctx.progress(2, 4, "Checking character and compatibility explanations")
            draft = draft_result.value
            claims = grounded_claims(draft)
            cited = sorted(
                {message_id for _, _, ids, _ in claims for message_id in ids},
                key=lambda mid: int(mid[1:]),
            )
            available_messages = {item.id: item for item in data.messages}
            evidence = [available_messages[item] for item in cited if item in available_messages]
            if {item.id for item in evidence} != set(cited):
                raise JobError("invalid_evidence", "Some cited messages could not be verified.")
            qa_prompt = load_prompt("universe_claim_qa")
            items = [
                {"id": claim_id, "text": text, "message_ids": ids, "participant_ids": people}
                for claim_id, text, ids, people in claims
            ]
            qa_result = await self.provider.generate_structured(
                StructuredRequest(
                    task="universe_claim_qa",
                    prompt_name=qa_prompt.name,
                    prompt_version=qa_prompt.version,
                    system=qa_prompt.system,
                    user=qa_prompt.render(
                        items=_json(items),
                        evidence=serialise_chat(data.participants, evidence),
                    ),
                    schema=UniverseClaimQA,
                    model=self.model,
                    job_id=ctx.job.id,
                    temperature=0.0,
                    extra_checks=_claim_check({claim_id for claim_id, *_ in claims}),
                )
            )
            try:
                reviewed = _filter(draft, {item.id: item for item in qa_result.value.verdicts})
                break
            except JobError as exc:
                if exc.category != "insufficient_evidence" or attempt == CREATION_ATTEMPTS:
                    raise
        assert reviewed is not None
        await ctx.progress(3, 4, "Saving the reviewed fictional universe")
        key = universe_key(self.model, config)
        artifact_id = await asyncio.to_thread(
            self._save,
            ctx.job.chat_id,
            key,
            {"config": config.model_dump(), "result": reviewed.model_dump(mode="json")},
        )
        await ctx.progress(4, 4, "Fictional universe ready")
        return artifact_id

    async def _inputs(
        self, chat_id: str
    ) -> tuple[ChatData, ConversationIntelligence, GroupAnalysis, dict[str, list[dict[str, Any]]]]:
        def read() -> tuple[
            ChatData, ConversationIntelligence, GroupAnalysis, dict[str, list[dict[str, Any]]]
        ]:
            with self.db.session_factory() as session:
                chat = session.get(Chat, chat_id)
                if chat is None:
                    raise JobError("chat_missing", "This chat is no longer available.")
                if chat.chat_type != "group":
                    raise JobError("group_required", "Fictional group universes need a group chat.")
                data = load_chat_data(session, chat)
                map_row = find_artifact(session, chat_id, intelligence.final_key(self.map_config))
                if map_row is None:
                    raise JobError("map_required", "Build the conversation map first.")
                group_row = find_artifact(session, chat_id, group_key(self.model))
                if group_row is None:
                    raise JobError("group_required", "Build the group portrait first.")
                mapping = ConversationIntelligence.model_validate(map_row.data["result"])
                group = GroupAnalysis.model_validate(group_row.data["result"])
                observations: dict[str, list[dict[str, Any]]] = {}
                for pid in data.participants:
                    row = find_artifact(
                        session, chat_id, observations_key(self.profile_settings, pid)
                    )
                    if row is not None:
                        raw_observations = cast(
                            list[dict[str, Any]], row.data.get("observations", [])
                        )
                        observations[pid] = [
                            item
                            for item in raw_observations
                            if item.get("verdict") in {"VALID", "WEAK_EVIDENCE"}
                        ][:3]
                return data, mapping, group, observations

        return await asyncio.to_thread(read)

    def _save(self, chat_id: str, key: ArtifactKey, payload: dict[str, object]) -> str:
        with self.db.session_factory() as session:
            chat = session.get(Chat, chat_id)
            if chat is None:
                raise JobError("chat_missing", "This chat is no longer available.")
            return save_artifact(session, chat_id, key, payload).id
