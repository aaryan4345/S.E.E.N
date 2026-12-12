from __future__ import annotations

import asyncio
from types import SimpleNamespace

from app.ai.gemini import GeminiProvider


class _Models:
    async def generate_content(self, *, model, contents, config):  # type: ignore[no-untyped-def]
        assert model == "test-image-model"
        assert "synthetic" in contents
        assert config.response_modalities == ["IMAGE"]
        assert config.image_config.aspect_ratio == "1:1"
        return SimpleNamespace(
            prompt_feedback=None,
            usage_metadata=None,
            candidates=[SimpleNamespace(finish_reason=None)],
            parts=[
                SimpleNamespace(
                    inline_data=SimpleNamespace(mime_type="image/png", data=b"\x89PNGdata")
                )
            ],
        )


class _Client:
    def __init__(self) -> None:
        self.aio = SimpleNamespace(models=_Models())


def test_gemini_image_call_returns_image_and_records_metadata_only() -> None:
    async def record(value) -> None:  # type: ignore[no-untyped-def]
        calls.append(value)

    async def run() -> None:
        provider = GeminiProvider(client=_Client(), recorder=record)
        image = await provider.generate_image(
            prompt="A synthetic abstract paper boat.", model="test-image-model", job_id="job-test"
        )
        assert image.data == b"\x89PNGdata"
        assert image.mime_type == "image/png"
        assert image.model == "test-image-model"
        assert calls[0].task == "character_visual"
        assert calls[0].status == "ok"
        assert calls[0].job_id == "job-test"
        assert not hasattr(calls[0], "prompt")

    calls = []
    asyncio.run(run())
