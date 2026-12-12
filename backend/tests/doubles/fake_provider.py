"""TEST DOUBLE — an ``LLMProvider`` that returns scripted results. Never used outside tests.

Like the real provider it runs ``extra_checks`` and refuses output that fails them, so the
application-level validation path is exercised exactly as in production.
"""

from __future__ import annotations

import base64
from collections.abc import Callable
from typing import Any

from pydantic import BaseModel

from app.ai.errors import AIError, AIErrorCategory
from app.ai.types import GeneratedImage, ModelInfo, StructuredRequest, StructuredResult, TokenUsage

Responder = Callable[[StructuredRequest[Any]], BaseModel | AIError]


class FakeProvider:
    def __init__(self, responder: Responder) -> None:
        self.responder = responder
        self.requests: list[StructuredRequest[Any]] = []
        self.image_prompts: list[str] = []

    async def generate_structured[T: BaseModel](
        self, request: StructuredRequest[T]
    ) -> StructuredResult[T]:
        self.requests.append(request)
        outcome = self.responder(request)
        if isinstance(outcome, AIError):
            raise outcome
        value = request.schema.model_validate(outcome.model_dump())
        if request.extra_checks is not None and request.extra_checks(value):
            raise AIError(AIErrorCategory.INVALID_OUTPUT, detail="extra checks failed")
        return StructuredResult(
            value=value,
            model=request.model,
            model_version="fake",
            usage=TokenUsage(10, 5, 0),
            attempts=1,
            repaired=False,
            latency_ms=1,
        )

    async def list_models(self) -> list[ModelInfo]:
        return []

    async def generate_image(
        self, *, prompt: str, model: str, job_id: str | None = None
    ) -> GeneratedImage:
        """TEST DOUBLE: return a tiny labelled PNG fixture for API/storage tests only."""
        del job_id
        self.image_prompts.append(prompt)
        pixel = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+j5e8AAAAASUVORK5CYII="
        )
        return GeneratedImage(pixel, "image/png", model, 1)

    def tasks(self) -> list[str]:
        return [r.task for r in self.requests]
