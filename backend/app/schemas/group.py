"""Group and pair analysis API shapes."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.pipeline.group_schema import GroupAnalysis, PairAnalysis
from app.schemas.analysis import EvidenceMessage, JobOut


class GroupResult(BaseModel):
    artifact_id: str
    created_at: datetime
    data: GroupAnalysis
    reply_stats: list[dict[str, int | str]]
    evidence: dict[str, EvidenceMessage]


class GroupState(BaseModel):
    status: Literal["not_started", "queued", "running", "failed", "ready"]
    ai_available: bool
    map_ready: bool
    job: JobOut | None
    result: GroupResult | None


class PairRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    participant_a: str = Field(pattern=r"^p\d+$")
    participant_b: str = Field(pattern=r"^p\d+$")


class PairResult(BaseModel):
    artifact_id: str
    created_at: datetime
    participants: list[str]
    data: PairAnalysis
    evidence: dict[str, EvidenceMessage]


class PairState(BaseModel):
    status: Literal["not_started", "queued", "running", "failed", "ready"]
    job: JobOut | None
    result: PairResult | None
