"""Validated output contracts for the comparative fictional-universe engine."""

from __future__ import annotations

import hashlib
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.pipeline.intelligence_schema import MessageId, ParticipantId, keep_first

UNIVERSE_SCHEMA_VERSION = "universe_schema_v2"

UniverseKind = Literal[
    "anime", "superhero", "sitcom", "fantasy_kingdom", "horror_movie", "school_drama", "custom"
]
UniverseTone = Literal["comedy", "drama", "dark_comedy", "epic", "balanced"]
CompatibilityKind = Literal[
    "best_duo",
    "funniest_duo",
    "rival_duo",
    "best_team",
    "unlikely_alliance",
    "chaos_combination",
    "best_antagonist_candidates",
]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class UniverseConfig(_Model):
    kind: UniverseKind
    tone: UniverseTone = "balanced"
    custom_name: Annotated[str, Field(max_length=60)] = ""

    @model_validator(mode="after")
    def custom_name_required(self) -> UniverseConfig:
        name = self.custom_name.strip()
        if self.kind == "custom" and not name:
            raise ValueError("A name is required for a custom universe.")
        if self.kind != "custom" and name:
            raise ValueError("A custom name is only used for a custom universe.")
        self.custom_name = name
        return self

    @property
    def display_name(self) -> str:
        return self.custom_name if self.kind == "custom" else self.kind.replace("_", " ").title()

    @property
    def cache_hash(self) -> str:
        identity = f"{self.kind}\0{self.custom_name.casefold()}\0{self.tone}"
        return f"universe-sha256:{hashlib.sha256(identity.encode()).hexdigest()}"


Short = Annotated[str, Field(min_length=1, max_length=140)]
Prose = Annotated[str, Field(min_length=1, max_length=600)]
MessageIds = Annotated[list[MessageId], Field(min_length=1, max_length=8), keep_first(8)]
# Story writing (v2): several paragraphs' worth, so the season reads like a real show.
LongProse = Annotated[str, Field(min_length=1, max_length=1500)]
Paragraph = Annotated[str, Field(min_length=1, max_length=900)]


class CharacterAssignment(_Model):
    participant_id: ParticipantId
    role: Short
    archetype: Short
    superpower: Short
    fictional_weakness: Short
    backstory: Prose
    character_arc: Prose
    signature_move: Short
    catchphrase: Short
    explanation: Prose
    message_ids: MessageIds
    qa_verdict: Literal["VALID", "WEAK_EVIDENCE"] | None = None
    qa_reason: Annotated[str, Field(max_length=300)] | None = None


class UniverseEpisode(_Model):
    title: Short
    logline: Short
    story: Annotated[list[Paragraph], Field(min_length=2, max_length=3)]
    spotlight: Annotated[list[ParticipantId], Field(min_length=1, max_length=4)]
    key_scene: Prose
    cliffhanger: Short


class Compatibility(_Model):
    kind: CompatibilityKind
    title: Short
    participant_ids: Annotated[list[ParticipantId], Field(min_length=2, max_length=5)]
    explanation: Prose
    message_ids: MessageIds
    qa_verdict: Literal["VALID", "WEAK_EVIDENCE"] | None = None
    qa_reason: Annotated[str, Field(max_length=300)] | None = None


class UniverseDraft(_Model):
    series_title: Short
    tagline: Short
    genre: Short
    group_identity: Prose
    cast: Annotated[list[CharacterAssignment], Field(min_length=2, max_length=40)]
    setting: LongProse
    main_conflict: LongProse
    season_arc: LongProse
    episodes: Annotated[list[UniverseEpisode], Field(min_length=5, max_length=10)]
    finale: LongProse
    post_credit_scene: Prose
    compatibility: Annotated[list[Compatibility], Field(min_length=5, max_length=7)]


class UniverseStored(UniverseDraft):
    """A universe after evidence review: pairings the chat cannot support are left out, so a
    chat with no evidence of, say, a rivalry has no rival duo. Generation still asks for all."""

    compatibility: Annotated[list[Compatibility], Field(max_length=7)]


class UniverseClaimVerdict(_Model):
    id: Annotated[str, Field(pattern=r"^[uc]\d+$")]
    verdict: Literal[
        "VALID", "WEAK_EVIDENCE", "UNSUPPORTED", "CONTRADICTED", "DUPLICATE", "INAPPROPRIATE"
    ]
    reason: Annotated[str, Field(min_length=1, max_length=300)]


class UniverseClaimQA(_Model):
    verdicts: Annotated[list[UniverseClaimVerdict], Field(max_length=60)]


def grounded_claims(draft: UniverseDraft) -> list[tuple[str, str, list[str], list[str]]]:
    """Flatten only evidence-grounded character and compatibility claims for QA."""
    claims: list[tuple[str, str, list[str], list[str]]] = []
    for index, character in enumerate(draft.cast):
        claims.append(
            (
                f"c{index}",
                f"{character.role}: {character.explanation}",
                character.message_ids,
                [character.participant_id],
            )
        )
    for index, compatibility in enumerate(draft.compatibility):
        claims.append(
            (
                f"u{index}",
                f"{compatibility.title}: {compatibility.explanation}",
                compatibility.message_ids,
                compatibility.participant_ids,
            )
        )
    return claims
