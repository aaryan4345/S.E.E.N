"""Real image-provider check, using a generic synthetic-art prompt only."""

from __future__ import annotations

import asyncio

import pytest

from app.ai.errors import AIError, AIErrorCategory
from app.ai.gemini import GeminiProvider
from app.core.config import GeminiTier, Settings
from app.services.image_storage import validate_image

pytestmark = pytest.mark.live


def test_gemini_generates_one_synthetic_original_image() -> None:
    settings = Settings()
    if not settings.ai_configured:
        pytest.skip("GEMINI_API_KEY is not configured")
    provider = GeminiProvider.from_settings(settings)
    try:
        image = asyncio.run(
            provider.generate_image(
                model=settings.gemini_image_model,
                prompt=(
                    "Create an original abstract illustration of three tiny paper boats crossing "
                    "a night-sky sea. No people, text, logos, or known fictional characters."
                ),
            )
        )
    except AIError as exc:
        if settings.gemini_tier is GeminiTier.FREE and exc.category in {
            AIErrorCategory.QUOTA_EXHAUSTED,
            AIErrorCategory.MODEL_UNAVAILABLE,
            AIErrorCategory.BAD_REQUEST,
        }:
            pytest.skip("Gemini image generation is unavailable to this free-tier key")
        raise
    validate_image(image.data, image.mime_type)
    assert image.latency_ms > 0
