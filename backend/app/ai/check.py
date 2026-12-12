"""Check the configured Gemini setup: ``python -m app.ai.check [--smoke]``.

Prints the tier, whether each configured model ID is offered to this key, and (with ``--smoke``)
runs one small structured call on fictional data. Never prints the API key.
"""

from __future__ import annotations

import argparse
import asyncio
import sys

from app.ai.errors import AIError
from app.ai.gemini import GeminiProvider
from app.ai.smoke import run_smoke
from app.core.config import Settings


async def _main(smoke: bool) -> int:
    settings = Settings()
    print(f"AI configured: {settings.ai_configured} | tier: {settings.gemini_tier.value}")
    try:
        provider = GeminiProvider.from_settings(settings)
        models = {m.id: m for m in await provider.list_models()}
    except AIError as exc:
        print(f"FAILED: {exc.category.value} ({exc.detail}) - {exc.user_message}")
        return 1
    print(f"models offered to this key: {len(models)}")
    ok = True
    configured = {
        "GEMINI_TEXT_MODEL": (settings.gemini_text_model, "generateContent"),
        "GEMINI_FAST_MODEL": (settings.gemini_fast_model, "generateContent"),
        "GEMINI_IMAGE_MODEL": (settings.gemini_image_model, "generateContent"),
        "GEMINI_EMBED_MODEL": (settings.gemini_embed_model, "embedContent"),
    }
    for env, (model_id, action) in configured.items():
        info = models.get(model_id)
        found = info is not None and action in info.supported_actions
        ok &= found
        print(f"  {env:20s} {model_id:28s} {'listed' if found else 'NOT LISTED for ' + action}")
    if smoke:
        try:
            result = await run_smoke(provider, settings.gemini_text_model)
        except AIError as exc:
            print(f"smoke FAILED: {exc.category.value} ({exc.detail})")
            return 1
        v = result.value
        print(
            f"smoke OK: model={result.model_version} attempts={result.attempts} "
            f"repaired={result.repaired} latency={result.latency_ms}ms "
            f"tokens in/out/thinking={result.usage.input_tokens}/{result.usage.output_tokens}/"
            f"{result.usage.thinking_tokens}"
        )
        print(
            f"  injection reported: {v.contains_instructions_to_ai} | languages: {v.languages_used}"
        )
        print(f"  summary: {v.summary}")
    return 0 if ok else 2


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--smoke", action="store_true", help="also run one small structured call")
    sys.exit(asyncio.run(_main(parser.parse_args().smoke)))


if __name__ == "__main__":
    main()
