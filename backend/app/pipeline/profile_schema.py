"""Phase 5 schemas: behavioural observations, verification verdicts, personality profile,
character matches and roasts.

Chain of evidence: every observation cites real message IDs; every profile claim, character match
and roast cites observation IDs. Quotes are never generated (evidence text is re-read from the
database). Numbers never come from the model: prose may only use ``{{stat}}`` placeholders, which
Python fills from measured statistics (see ``app/pipeline/stat_text.py``).
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.pipeline.intelligence_schema import MessageId

PROFILE_SCHEMA_VERSION = "profile_schema_v1"

ObservationId = Annotated[str, Field(pattern=r"^o\d+$")]
RoastId = Annotated[str, Field(pattern=r"^r\d+$")]
Short = Annotated[str, Field(min_length=1, max_length=100)]
Prose = Annotated[str, Field(min_length=1, max_length=500)]
ObsRefs = Annotated[list[ObservationId], Field(min_length=1, max_length=6)]

ObservationCategory = Literal[
    "communication_fingerprint",
    "humour_mechanics",
    "conversation_habits",
    "topic_behaviour",
    "argument_patterns",
    "interaction_patterns",
    "contradictions",
    "signature_behaviours",
    "group_contribution",
    "temporal_changes",
]
Frequency = Literal["one_off", "occasional", "recurring", "constant"]
Strength = Literal["strong", "moderate", "weak"]
Confidence = Literal["high", "medium", "low"]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


# --- Stage 2: behavioural extraction ---------------------------------------------------------


class Observation(_Model):
    id: ObservationId
    category: ObservationCategory
    title: Short
    observation: Prose
    explanation: Prose
    context: Prose
    frequency: Frequency
    message_ids: Annotated[list[MessageId], Field(min_length=1, max_length=10)]
    evidence_strength: Strength
    confidence: Confidence
    alternative_interpretation: Prose


class BehaviourExtraction(_Model):
    observations: Annotated[list[Observation], Field(max_length=24)]
    uncertainties: Annotated[list[Prose], Field(max_length=6)]


# --- Stage 6: verification -------------------------------------------------------------------

Verdict = Literal[
    "VALID", "WEAK_EVIDENCE", "UNSUPPORTED", "CONTRADICTED", "DUPLICATE", "INAPPROPRIATE"
]
DROPPED_OBSERVATION_VERDICTS = frozenset(
    {"UNSUPPORTED", "CONTRADICTED", "DUPLICATE", "INAPPROPRIATE"}
)
# A roast has to land on solid ground: weak ones are dropped too.
DROPPED_ROAST_VERDICTS = DROPPED_OBSERVATION_VERDICTS | {"WEAK_EVIDENCE"}


class ItemVerdict(_Model):
    id: Annotated[str, Field(pattern=r"^[or]\d+$")]
    verdict: Verdict
    reason: Annotated[str, Field(min_length=1, max_length=300)]


class QAReport(_Model):
    verdicts: Annotated[list[ItemVerdict], Field(max_length=30)]


# --- Stage 3: personality synthesis ----------------------------------------------------------


class Claim(_Model):
    text: Prose
    observation_ids: ObsRefs


class Trait(_Model):
    name: Annotated[str, Field(min_length=1, max_length=60)]
    explanation: Prose
    observation_ids: ObsRefs


class PersonalityProfile(_Model):
    archetype: Annotated[str, Field(min_length=1, max_length=60)]
    title: Short
    signature_sentence: Annotated[str, Field(min_length=1, max_length=220)]
    narrative: Annotated[
        list[Annotated[str, Field(min_length=1, max_length=900)]], Field(min_length=1, max_length=5)
    ]
    narrative_observation_ids: Annotated[list[ObservationId], Field(min_length=1, max_length=12)]
    signature_traits: Annotated[list[Trait], Field(min_length=1, max_length=6)]
    communication_fingerprint: Claim
    humour_profile: Claim
    conversation_habits: Annotated[list[Claim], Field(max_length=6)]
    distinctive_behaviours: Annotated[list[Claim], Field(max_length=6)]
    contradictions: Annotated[list[Claim], Field(max_length=4)]
    topic_behaviour: Annotated[list[Claim], Field(max_length=5)]
    group_role: Claim
    strengths: Annotated[list[Claim], Field(max_length=5)]
    blind_spots: Annotated[list[Claim], Field(max_length=4)]
    changes_over_time: Claim | None


# --- Stage 5: character matching -------------------------------------------------------------

MatchSlot = Literal["best", "second", "funniest", "villain", "contrast"]
MATCH_SLOTS: tuple[MatchSlot, ...] = ("best", "second", "funniest", "villain", "contrast")
Fit = Literal["uncanny", "strong", "partial", "opposite"]


class CharacterMatch(_Model):
    slot: MatchSlot
    character_id: Annotated[str, Field(pattern=r"^[a-z0-9_]+$")]
    fit: Fit
    headline: Short
    similarities: Annotated[list[Claim], Field(min_length=1, max_length=3)]
    differences: Annotated[list[Claim], Field(min_length=1, max_length=2)]


class CharacterMatches(_Model):
    matches: Annotated[list[CharacterMatch], Field(min_length=5, max_length=5)]


# --- Stage 5: roasts -------------------------------------------------------------------------

RoastCategory = Literal[
    "overall_personality",
    "communication_habits",
    "humour",
    "contradictions",
    "group_role",
    "fictional_comparison",
]


class Roast(_Model):
    id: RoastId
    category: RoastCategory
    text: Annotated[str, Field(min_length=1, max_length=320)]
    observation_ids: Annotated[list[ObservationId], Field(min_length=1, max_length=4)]


class RoastSet(_Model):
    roasts: Annotated[list[Roast], Field(max_length=12)]


# --- helpers ---------------------------------------------------------------------------------


def profile_claims(profile: PersonalityProfile) -> list[tuple[str, list[str]]]:
    """Every (field path, cited observation IDs) pair in a profile."""
    claims: list[tuple[str, list[str]]] = [("narrative", profile.narrative_observation_ids)]
    for i, trait in enumerate(profile.signature_traits):
        claims.append((f"signature_traits.{i}", trait.observation_ids))
    for field in ("communication_fingerprint", "humour_profile", "group_role", "changes_over_time"):
        claim = getattr(profile, field)
        if claim is not None:
            claims.append((field, claim.observation_ids))
    for field in (
        "conversation_habits",
        "distinctive_behaviours",
        "contradictions",
        "topic_behaviour",
        "strengths",
        "blind_spots",
    ):
        for i, claim in enumerate(getattr(profile, field)):
            claims.append((f"{field}.{i}", claim.observation_ids))
    return claims


def profile_prose(profile: PersonalityProfile) -> list[tuple[str, str]]:
    """Every (field path, generated text) pair in a profile, for number/placeholder checks."""
    texts: list[tuple[str, str]] = [
        ("archetype", profile.archetype),
        ("title", profile.title),
        ("signature_sentence", profile.signature_sentence),
    ]
    texts += [(f"narrative.{i}", p) for i, p in enumerate(profile.narrative)]
    for i, trait in enumerate(profile.signature_traits):
        texts += [(f"signature_traits.{i}.name", trait.name)]
        texts += [(f"signature_traits.{i}.explanation", trait.explanation)]
    for field in ("communication_fingerprint", "humour_profile", "group_role", "changes_over_time"):
        claim = getattr(profile, field)
        if claim is not None:
            texts.append((field, claim.text))
    for field in (
        "conversation_habits",
        "distinctive_behaviours",
        "contradictions",
        "topic_behaviour",
        "strengths",
        "blind_spots",
    ):
        texts += [(f"{field}.{i}", c.text) for i, c in enumerate(getattr(profile, field))]
    return texts
