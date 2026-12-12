"""Visual generation API contracts."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.pipeline.universe_schema import UniverseConfig
from app.schemas.analysis import JobOut


class VisualRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    config: UniverseConfig
    subject: str = Field(pattern=r"^(poster|p[1-9][0-9]*)$")


class VisualSpec(BaseModel):
    style_direction: str
    character_design: str
    composition: str


class VisualAssetOut(BaseModel):
    id: str
    subject: str
    mime_type: str
    url: str
    visual_spec: VisualSpec
    created_at: datetime


class VisualState(BaseModel):
    status: Literal["not_started", "queued", "running", "failed", "ready", "unavailable"]
    config: UniverseConfig
    subject: str
    ai_available: bool
    job: JobOut | None
    asset: VisualAssetOut | None
    visual_spec: VisualSpec | None
