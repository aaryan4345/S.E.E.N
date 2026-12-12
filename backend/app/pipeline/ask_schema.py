"""Validated answer contract for retrieved-message Q&A."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field


class AskDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answerable: bool
    answer: Annotated[str, Field(min_length=1, max_length=1200)]
    message_ids: Annotated[list[str], Field(max_length=8)]
