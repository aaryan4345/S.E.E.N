"""API response contracts for generated fictional universes."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.pipeline.universe_schema import UniverseConfig, UniverseStored
from app.schemas.analysis import EvidenceMessage, JobOut


class UniverseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    config: UniverseConfig


class UniverseResult(BaseModel):
    artifact_id: str
    created_at: datetime
    config: UniverseConfig
    data: UniverseStored
    evidence: dict[str, EvidenceMessage]


class UniverseState(BaseModel):
    status: Literal["not_started", "queued", "running", "failed", "ready"]
    config: UniverseConfig
    ai_available: bool
    map_ready: bool
    group_ready: bool
    job: JobOut | None
    result: UniverseResult | None
