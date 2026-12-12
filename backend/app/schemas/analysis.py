"""API shapes for statistics, jobs and stage-1 results."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.pipeline.intelligence_schema import ConversationIntelligence


class JobOut(BaseModel):
    id: str
    kind: str
    status: Literal["queued", "running", "succeeded", "failed"]
    progress_done: int
    progress_total: int
    step_label: str
    error_category: str | None
    error_message: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class EvidenceMessage(BaseModel):
    id: str
    participant_id: str | None
    sent_at: datetime
    kind: str
    text: str


class IntelligenceResult(BaseModel):
    artifact_id: str
    created_at: datetime
    model_id: str
    prompt_version: str
    parts: int
    data: ConversationIntelligence
    evidence: dict[str, EvidenceMessage]


class IntelligenceState(BaseModel):
    status: Literal["not_started", "queued", "running", "failed", "ready"]
    ai_available: bool
    ai_consent_at: datetime | None
    job: JobOut | None
    result: IntelligenceResult | None


class AnalyseRequest(BaseModel):
    consent: bool = False
