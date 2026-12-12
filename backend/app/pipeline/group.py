"""Group and on-demand pair analysis, with deterministic citation checks."""

from __future__ import annotations

import asyncio
import json
import re
from collections.abc import Callable
from typing import Any

from app.ai.evidence import citation_problems
from app.ai.provider import LLMProvider
from app.ai.serialize import serialise_chat
from app.ai.types import StructuredRequest
from app.core.config import Settings
from app.db.models import Chat
from app.db.session import Database
from app.jobs.runner import JobContext, JobError
from app.pipeline import intelligence
from app.pipeline.group_schema import (
    GROUP_SCHEMA_VERSION,
    ClaimQA,
    ClaimVerdict,
    GroupAnalysis,
    GroupClaim,
    PairAnalysis,
    Verdict,
    cited_ids,
    cited_participants,
)
from app.pipeline.intelligence_schema import ConversationIntelligence
from app.prompts.registry import load_prompt
from app.services.artifacts import ArtifactKey, find_artifact, save_artifact
from app.services.chat_data import ChatData, load_chat_data

GROUP_JOB = "group_analysis"
PAIR_JOB = "pair_analysis"
GROUP_KIND = "group_analysis"
PAIR_KIND = "pair_analysis"
_DROPPED_VERDICTS = {"UNSUPPORTED", "CONTRADICTED", "DUPLICATE", "INAPPROPRIATE"}


def _json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def _version(name: str) -> str:
    p = load_prompt(name)
    return f"{p.name}_v{p.version}"


def group_key(model: str) -> ArtifactKey:
    return ArtifactKey(
        GROUP_KIND,
        "group",
        f"{_version('group_analysis')}+{_version('group_claim_qa')}",
        GROUP_SCHEMA_VERSION,
        model,
    )


def pair_key(model: str, a: str, b: str) -> ArtifactKey:
    first, second = sorted((a, b))
    return ArtifactKey(
        PAIR_KIND,
        f"{first}:{second}",
        f"{_version('pair_analysis')}+{_version('group_claim_qa')}",
        GROUP_SCHEMA_VERSION,
        model,
    )


# Words that would claim popularity, hierarchy or romance. "status" only in its social sense:
# alone it also matched harmless "status update" / "status check" and failed group analyses.
_FORBIDDEN = re.compile(
    r"\b(popular|popularity|hierarchy|rank(?:ed|ing)?|leader(?:ship)?|boss|"
    r"social status|(?:high|low|higher|lower)[- ]status|status symbol|"
    r"romance|romantic|in love|dating|"
    r"(?:a|has|had|have|having|secret|their|his|her) crush|crush(?:es|ing)? on|"
    r"(?:a|the|as a|power) couple(?! (?:of|more)\b| \w+s\b)|couples)\b",
    re.I,
)


def _checks(
    schema: type[GroupAnalysis] | type[PairAnalysis],
    valid_messages: set[str],
    valid_people: set[str],
) -> Callable[[Any], list[str]]:
    def check(result: Any) -> list[str]:
        issues = citation_problems("analysis", cited_ids(result), valid_messages)
        unknown = sorted(set(cited_participants(result)) - valid_people)
        if unknown:
            issues.append("- analysis: cites participant IDs not present in this chat")
        if isinstance(result, GroupAnalysis) and any(
            not role.participant_ids for role in result.roles
        ):
            issues.append("- roles: cite at least one participant ID for each role")
        # Name the matched words (from our fixed list, never chat text) so the repair turn knows
        # exactly what to rewrite.
        found = sorted({m.group(0).lower() for m in _FORBIDDEN.finditer(result.model_dump_json())})
        if found:
            issues.append(
                "- analysis: contains prohibited relationship or hierarchy language "
                f"({', '.join(found)}); rephrase without these words"
            )
        return issues

    return check


def _qa_check(expected: set[str]) -> Callable[[ClaimQA], list[str]]:
    def check(report: ClaimQA) -> list[str]:
        actual = [item.id for item in report.verdicts]
        if len(actual) != len(expected) or set(actual) != expected:
            return ["- verdicts: return exactly one verdict for every supplied claim ID"]
        return []

    return check


class GroupStage:
    def __init__(self, db: Database, provider: LLMProvider | None, settings: Settings) -> None:
        model = settings.gemini_text_model
        self.db, self.provider, self.model = db, provider, model
        self.map_config = intelligence.IntelligenceConfig.from_settings(settings)

    async def run(self, ctx: JobContext) -> str:
        if self.provider is None:
            raise JobError("ai_unavailable", "AI analysis isn't set up on this server yet.")
        data, mapping, replies = await self._inputs(ctx.job.chat_id)
        await ctx.progress(0, 4, "Reading group patterns")
        prompt = load_prompt("group_analysis")
        people = {pid: name for pid, name in data.participants.items()}
        participants = _json(people)
        valid_ids = data.message_ids
        valid_people = set(data.participants)
        result = await self.provider.generate_structured(
            StructuredRequest(
                task="group_analysis",
                prompt_name=prompt.name,
                prompt_version=prompt.version,
                system=prompt.system,
                user=prompt.render(
                    chat_type=data.chat_type,
                    participants=participants,
                    chat_map=_json(mapping.model_dump(mode="json")),
                    reply_stats=_json(replies),
                ),
                schema=GroupAnalysis,
                model=self.model,
                job_id=ctx.job.id,
                extra_checks=_checks(GroupAnalysis, valid_ids, valid_people),
            )
        )
        await ctx.progress(2, 4, "Checking claims against cited messages")
        reviewed = await self._review(ctx, result.value, data, data.message_ids)
        payload: dict[str, object] = {
            "result": reviewed.model_dump(mode="json"),
            "reply_stats": replies,
        }
        artifact_id = await self._save(ctx.job.chat_id, group_key(self.model), payload)
        await ctx.progress(4, 4, "Group analysis ready")
        return artifact_id

    async def run_pair(self, ctx: JobContext) -> str:
        if self.provider is None:
            raise JobError("ai_unavailable", "AI analysis isn't set up on this server yet.")
        a, b = (
            str(ctx.job.params.get("participant_a", "")),
            str(ctx.job.params.get("participant_b", "")),
        )
        if a == b:
            raise JobError("invalid_pair", "Choose two different people.")
        data, mapping, replies = await self._inputs(ctx.job.chat_id)
        if a not in data.participants or b not in data.participants:
            raise JobError("invalid_pair", "Both people must be in this chat.")
        await ctx.progress(1, 4, "Finding their shared conversation patterns")
        relevant = [m for m in data.messages if m.participant_id in (a, b)]
        # Bound prompt size while retaining chronological coverage across the conversation.
        if len(relevant) > 80:
            stride = max(1, len(relevant) // 80)
            relevant = relevant[::stride][:80]
        pair_stats = [r for r in replies if {r["replier"], r["replied_to"]} == {a, b}]
        patterns = [
            p.model_dump(mode="json")
            for p in mapping.interaction_patterns
            if {a, b}.issubset(set(p.participant_ids))
        ]
        prompt = load_prompt("pair_analysis")
        names = {a: data.participants[a], b: data.participants[b]}
        result = await self.provider.generate_structured(
            StructuredRequest(
                task="pair_analysis",
                prompt_name=prompt.name,
                prompt_version=prompt.version,
                system=prompt.system,
                user=prompt.render(
                    pair=_json(names),
                    reply_stats=_json(pair_stats),
                    patterns=_json(patterns),
                    messages=serialise_chat(names, relevant),
                ),
                schema=PairAnalysis,
                model=self.model,
                job_id=ctx.job.id,
                extra_checks=_checks(PairAnalysis, {m.id for m in relevant}, {a, b}),
            )
        )
        await ctx.progress(2, 4, "Checking pair claims against cited messages")
        reviewed = await self._review(ctx, result.value, data, {m.id for m in relevant})
        artifact_id = await self._save(
            ctx.job.chat_id,
            pair_key(self.model, a, b),
            {"result": reviewed.model_dump(mode="json"), "participants": [a, b]},
        )
        await ctx.progress(4, 4, "Pair analysis ready")
        return artifact_id

    async def _review(
        self,
        ctx: JobContext,
        result: GroupAnalysis | PairAnalysis,
        data: ChatData,
        visible_ids: set[str],
    ) -> GroupAnalysis | PairAnalysis:
        assert self.provider is not None
        claims = _claims(result)
        numbered = [(f"g{i}", claim) for i, claim in enumerate(claims)]
        if not numbered:
            return result
        message_by_id = {message.id: message for message in data.messages}
        evidence_ids = sorted(
            {message_id for _, claim in numbered for message_id in claim.message_ids},
            key=lambda item: int(item[1:]),
        )
        if not set(evidence_ids).issubset(visible_ids):
            raise JobError(
                "invalid_evidence", "Some claims refer to messages that were not reviewed."
            )
        prompt = load_prompt("group_claim_qa")
        items = [
            {
                "id": item_id,
                "title": claim.title,
                "text": claim.text,
                "message_ids": claim.message_ids,
                "participant_ids": claim.participant_ids,
            }
            for item_id, claim in numbered
        ]
        cited_messages = [message_by_id[mid] for mid in evidence_ids]

        qa = await self.provider.generate_structured(
            StructuredRequest(
                task="group_claim_qa",
                prompt_name=prompt.name,
                prompt_version=prompt.version,
                system=prompt.system,
                user=prompt.render(
                    items=_json(items),
                    evidence=serialise_chat(data.participants, cited_messages),
                ),
                schema=ClaimQA,
                model=self.model,
                job_id=ctx.job.id,
                temperature=0.0,
                extra_checks=_qa_check({item_id for item_id, _ in numbered}),
            )
        )
        verdicts = {item.id: item for item in qa.value.verdicts}
        return _filter_claims(result, verdicts)

    async def _inputs(
        self, chat_id: str
    ) -> tuple[ChatData, ConversationIntelligence, list[dict[str, int | str]]]:
        def read() -> tuple[ChatData, ConversationIntelligence, list[dict[str, int | str]]]:
            from app.db.models import Chat

            with self.db.session_factory() as session:
                chat = session.get(Chat, chat_id)
                if chat is None:
                    raise JobError("chat_missing", "This chat is no longer available.")
                data = load_chat_data(session, chat)
                row = find_artifact(session, chat_id, intelligence.final_key(self.map_config))
                if row is None:
                    raise JobError("map_required", "Build the conversation map first.")
                mapping = ConversationIntelligence.model_validate(row.data["result"])
                from app.services.analytics import get_or_compute_analytics

                analytics = get_or_compute_analytics(session, chat)
                reply_stats = [r.model_dump(mode="json") for r in analytics.reply_pairs]
                return data, mapping, reply_stats

        return await asyncio.to_thread(read)

    async def _save(self, chat_id: str, key: ArtifactKey, payload: dict[str, object]) -> str:
        def save() -> str:
            with self.db.session_factory() as session:
                chat = session.get(Chat, chat_id)
                if chat is None:
                    raise JobError("chat_missing", "This chat is no longer available.")
                return save_artifact(session, chat_id, key, payload).id

        return await asyncio.to_thread(save)


def _filter_claims(
    result: GroupAnalysis | PairAnalysis, verdicts: dict[str, ClaimVerdict]
) -> GroupAnalysis | PairAnalysis:
    claims = _claims(result)
    numbered = [(f"g{i}", claim) for i, claim in enumerate(claims)]
    kept: dict[str, GroupClaim] = {}
    for item_id, claim in numbered:
        decision = verdicts[item_id]
        verdict: Verdict = decision.verdict
        if _FORBIDDEN.search(f"{claim.title} {claim.text}"):
            verdict = "INAPPROPRIATE"
            reason = "Prohibited hierarchy or relationship inference."
        else:
            reason = decision.reason
        if verdict in _DROPPED_VERDICTS:
            continue
        kept[item_id] = claim.model_copy(update={"qa_verdict": verdict, "qa_reason": reason})

    required = ["g0"] if isinstance(result, GroupAnalysis) else ["g0", f"g{len(claims) - 1}"]
    if any(item_id not in kept for item_id in required):
        raise JobError(
            "insufficient_evidence",
            "The main group or pair claims did not pass evidence review, so no result was saved.",
        )
    return _replace_claims(result, kept)


def _claims(result: GroupAnalysis | PairAnalysis) -> list[GroupClaim]:
    if isinstance(result, GroupAnalysis):
        return [
            result.overview,
            *result.dynamics,
            *result.collective_humour,
            *result.roles,
            *result.awards,
        ]
    return [result.dynamic, *result.similarities, *result.differences, result.collaboration]


def _replace_claims(
    result: GroupAnalysis | PairAnalysis, kept: dict[str, GroupClaim]
) -> GroupAnalysis | PairAnalysis:
    cursor = 0

    def section(items: list[GroupClaim]) -> list[GroupClaim]:
        nonlocal cursor
        found: list[GroupClaim] = []
        for _claim in items:
            if (replacement := kept.get(f"g{cursor}")) is not None:
                found.append(replacement)
            cursor += 1
        return found

    if isinstance(result, GroupAnalysis):
        overview = kept["g0"]
        cursor = 1
        return result.model_copy(
            update={
                "overview": overview,
                "dynamics": section(result.dynamics),
                "collective_humour": section(result.collective_humour),
                "roles": section(result.roles),
                "awards": section(result.awards),
            }
        )
    dynamic = kept["g0"]
    cursor = 1
    similarities = section(result.similarities)
    differences = section(result.differences)
    collaboration = kept[f"g{len(_claims(result)) - 1}"]
    return result.model_copy(
        update={
            "dynamic": dynamic,
            "similarities": similarities,
            "differences": differences,
            "collaboration": collaboration,
        }
    )
