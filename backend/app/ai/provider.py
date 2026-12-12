"""The interface every AI provider implements. Pipeline code depends on this, not on Gemini."""

from __future__ import annotations

from typing import Protocol

from pydantic import BaseModel

from app.ai.types import GeneratedImage, ModelInfo, StructuredRequest, StructuredResult


class LLMProvider(Protocol):
    async def generate_structured[T: BaseModel](
        self, request: StructuredRequest[T]
    ) -> StructuredResult[T]: ...

    async def generate_image(
        self, *, prompt: str, model: str, job_id: str | None = None
    ) -> GeneratedImage: ...

    async def list_models(self) -> list[ModelInfo]: ...
