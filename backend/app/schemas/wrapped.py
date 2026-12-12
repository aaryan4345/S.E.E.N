"""Wrapped recap response shapes."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.analysis import JobOut


class WrappedRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    year: int = Field(ge=2000, le=2100)
    participant_id: str | None = Field(default=None, pattern=r"^p\d+$")
    regenerate: bool = False


class WrappedState(BaseModel):
    status: Literal["not_started", "queued", "running", "failed", "ready"]
    year: int
    participant_id: str | None
    job: JobOut | None = None
    artifact_id: str | None = None
    created_at: datetime | None = None
    facts: dict[str, Any] | None = None
    narrative: dict[str, str] | None = None


class LoreState(BaseModel):
    status: Literal["map_required", "ready"]
    overview: str | None = None
    topics: list[dict[str, Any]] = Field(default_factory=list)
    running_jokes: list[dict[str, Any]] = Field(default_factory=list)
    references: list[dict[str, Any]] = Field(default_factory=list)
    nicknames: list[dict[str, Any]] = Field(default_factory=list)
    traditions: list[dict[str, Any]] = Field(default_factory=list)
    interaction_patterns: list[dict[str, Any]] = Field(default_factory=list)
    incidents: list[dict[str, Any]] = Field(default_factory=list)
    periods: list[dict[str, Any]] = Field(default_factory=list)
    evidence: dict[str, dict[str, Any]] = Field(default_factory=dict)
