"""Validated narrative fields for deterministic Wrapped facts."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field


class WrappedNarrative(BaseModel):
    model_config = ConfigDict(extra="forbid")

    headline: Annotated[str, Field(min_length=1, max_length=120)]
    year_summary: Annotated[str, Field(min_length=1, max_length=240)] = Field(
        description="A single-sentence year summary without quantities or rankings"
    )
    highlight: Annotated[str, Field(min_length=1, max_length=400)]
