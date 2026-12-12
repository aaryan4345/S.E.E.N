"""Ask AI request, readiness and evidence response shapes."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.analysis import EvidenceMessage


class AskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: Annotated[str, Field(min_length=1, max_length=500)]
    participant_id: Annotated[str, Field(pattern=r"^p\d+$")] | None = None
    consent: bool = False


class AskStatus(BaseModel):
    ai_available: bool
    ai_consent_at: datetime | None


class AskResult(BaseModel):
    answer: str
    not_found: bool
    citations: list[str]
    evidence: dict[str, EvidenceMessage]
