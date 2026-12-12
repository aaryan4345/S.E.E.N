"""Structured group analysis outputs with message-level citations."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.pipeline.intelligence_schema import MessageId, ParticipantId, keep_first

GROUP_SCHEMA_VERSION = "group_schema_v2"
Text = Annotated[str, Field(min_length=1, max_length=600)]
Ids = Annotated[list[MessageId], Field(min_length=1, max_length=8), keep_first(8)]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class GroupClaim(_Model):
    title: Annotated[str, Field(min_length=1, max_length=100)]
    text: Text
    message_ids: Ids
    participant_ids: Annotated[list[ParticipantId], Field(max_length=12)] = Field(
        default_factory=list
    )
    qa_verdict: (
        Literal[
            "VALID", "WEAK_EVIDENCE", "UNSUPPORTED", "CONTRADICTED", "DUPLICATE", "INAPPROPRIATE"
        ]
        | None
    ) = None
    qa_reason: Annotated[str, Field(max_length=300)] | None = None


class GroupAnalysis(_Model):
    archetype: Annotated[str, Field(min_length=1, max_length=100)]
    overview: GroupClaim
    dynamics: Annotated[list[GroupClaim], Field(max_length=8)]
    collective_humour: Annotated[list[GroupClaim], Field(max_length=6)]
    roles: Annotated[list[GroupClaim], Field(max_length=12)]
    awards: Annotated[list[GroupClaim], Field(max_length=8)]
    uncertainties: Annotated[list[Text], Field(max_length=6)]


class PairAnalysis(_Model):
    dynamic: GroupClaim
    similarities: Annotated[list[GroupClaim], Field(max_length=4)]
    differences: Annotated[list[GroupClaim], Field(max_length=4)]
    collaboration: GroupClaim


def cited_ids(result: GroupAnalysis | PairAnalysis) -> list[str]:
    claims: list[GroupClaim]
    if isinstance(result, GroupAnalysis):
        claims = [
            result.overview,
            *result.dynamics,
            *result.collective_humour,
            *result.roles,
            *result.awards,
        ]
    else:
        claims = [result.dynamic, *result.similarities, *result.differences, result.collaboration]
    return [message_id for claim in claims for message_id in claim.message_ids]


def cited_participants(result: GroupAnalysis | PairAnalysis) -> list[str]:
    claims: list[GroupClaim]
    if isinstance(result, GroupAnalysis):
        claims = [
            result.overview,
            *result.dynamics,
            *result.collective_humour,
            *result.roles,
            *result.awards,
        ]
    else:
        claims = [result.dynamic, *result.similarities, *result.differences, result.collaboration]
    return [pid for claim in claims for pid in claim.participant_ids]


Verdict = Literal[
    "VALID", "WEAK_EVIDENCE", "UNSUPPORTED", "CONTRADICTED", "DUPLICATE", "INAPPROPRIATE"
]


class ClaimVerdict(_Model):
    id: Annotated[str, Field(pattern=r"^g\d+$")]
    verdict: Verdict
    reason: Annotated[str, Field(min_length=1, max_length=300)]


class ClaimQA(_Model):
    verdicts: Annotated[list[ClaimVerdict], Field(max_length=50)]
