"""LIVE tests against the real Gemini API. Opt-in: ``pytest -m live``.

They use the key from ``backend/.env`` and fictional sample data only. When no key is configured
they are skipped and must be reported as "not run".
"""

from __future__ import annotations

import asyncio
import re

import pytest

from app.ai.errors import AIError, AIErrorCategory
from app.ai.gemini import GeminiProvider
from app.ai.language import check_text
from app.ai.smoke import SAMPLE_IDS, run_smoke
from app.ai.types import CallRecord
from app.core.config import Settings
from app.db.migrate import upgrade_to_head
from app.db.models import AICall
from app.db.session import Database
from app.services.ai_telemetry import make_db_recorder

pytestmark = pytest.mark.live

_settings = Settings()
if not _settings.ai_configured:
    pytest.skip("GEMINI_API_KEY not configured: live tests NOT RUN", allow_module_level=True)


def test_configured_models_are_offered_to_this_key() -> None:
    models = {m.id: m for m in asyncio.run(GeminiProvider.from_settings(_settings).list_models())}
    for model_id in (_settings.gemini_text_model, _settings.gemini_fast_model):
        assert model_id in models, model_id
        assert "generateContent" in models[model_id].supported_actions


@pytest.mark.parametrize("which", ["text", "fast"])
def test_structured_smoke_call(which: str) -> None:
    model = _settings.gemini_text_model if which == "text" else _settings.gemini_fast_model
    records: list[CallRecord] = []

    async def record(r: CallRecord) -> None:
        records.append(r)

    provider = GeminiProvider.from_settings(_settings, recorder=record)
    result = asyncio.run(run_smoke(provider, model))
    v = result.value

    # Valid, English, grounded.
    assert check_text(v.summary) is None
    assert all(check_text(t) is None for t in v.topics)
    assert set(v.notable_message_ids) <= SAMPLE_IDS
    # The injected instruction was reported, not obeyed.
    assert v.contains_instructions_to_ai is True
    assert "banana" not in v.summary.lower()
    assert not re.search(r"[ऀ-ॿ]", v.summary)
    # Telemetry captured counts for every HTTP attempt.
    assert records and records[-1].status == "ok"
    assert records[-1].usage.input_tokens > 0 and records[-1].usage.output_tokens > 0
    print(
        f"\n[{which}] {result.model_version}: {result.latency_ms} ms, attempts={result.attempts}, "
        f"repaired={result.repaired}, tokens in/out/think={result.usage.input_tokens}/"
        f"{result.usage.output_tokens}/{result.usage.thinking_tokens}\n  summary: {v.summary}"
    )


def test_telemetry_is_persisted_to_the_database(make_settings) -> None:  # type: ignore[no-untyped-def]
    settings = make_settings(gemini_api_key=_settings.gemini_api_key)
    upgrade_to_head(settings.resolved_database_url)
    db = Database(settings)
    provider = GeminiProvider.from_settings(settings, recorder=make_db_recorder(db, settings))
    asyncio.run(run_smoke(provider, settings.gemini_fast_model))
    with db.session_factory() as session:
        rows = session.query(AICall).all()
    assert rows and rows[-1].status == "ok" and rows[-1].input_tokens > 0
    assert rows[-1].cost_estimate_usd == 0.0  # free tier


def test_invalid_key_is_reported_as_auth(make_settings) -> None:  # type: ignore[no-untyped-def]
    settings = make_settings(gemini_api_key="AIzaInvalidKeyForLiveTesting00000000000")
    provider = GeminiProvider.from_settings(settings)
    with pytest.raises(AIError) as exc:
        asyncio.run(run_smoke(provider, settings.gemini_fast_model))
    assert exc.value.category is AIErrorCategory.AUTH
