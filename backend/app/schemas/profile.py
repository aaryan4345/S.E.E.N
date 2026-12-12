"""API shapes for the People tab and individual profiles (Phase 5)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.analytics.models import ParticipantStats
from app.catalog import CatalogCharacter
from app.pipeline.profile_config import AnalysisConfig
from app.pipeline.profile_schema import (
    CharacterMatch,
    Confidence,
    Frequency,
    ObservationCategory,
    PersonalityProfile,
    Roast,
    Strength,
    Verdict,
)
from app.schemas.analysis import EvidenceMessage, JobOut

Status = Literal["not_started", "queued", "running", "failed", "ready"]


class PersonSummary(BaseModel):
    id: str
    display_name: str
    message_count: int
    text_messages: int
    eligible: bool
    status: Status
    job: JobOut | None


class PeopleState(BaseModel):
    map_ready: bool
    ai_available: bool
    ai_consent_at: datetime | None
    min_text_messages: int
    people: list[PersonSummary]


class VerifiedObservation(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str
    category: ObservationCategory
    title: str
    observation: str
    explanation: str
    context: str
    frequency: Frequency
    message_ids: list[str]
    evidence_strength: Strength
    confidence: Confidence
    alternative_interpretation: str
    verdict: Verdict
    qa_reason: str


class MatchOut(CharacterMatch):
    character: CatalogCharacter


class RoastsOut(BaseModel):
    items: list[Roast]
    variant: int
    dropped: dict[str, int]


class ProfileState(BaseModel):
    participant_id: str
    display_name: str
    eligible: bool
    unavailable_reason: str | None
    status: Status
    job: JobOut | None
    config: AnalysisConfig
    measured: ParticipantStats | None
    observations: list[VerifiedObservation] | None
    observations_dropped: dict[str, int]
    frequency_adjustments: int
    profile: PersonalityProfile | None
    matches: list[MatchOut] | None
    roasts: RoastsOut | None
    evidence: dict[str, EvidenceMessage]


class ProfileRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    config: AnalysisConfig = AnalysisConfig()
