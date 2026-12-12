"""Cost estimates from a configured price table. Unknown prices stay ``None`` — never guessed."""

from __future__ import annotations

from app.ai.types import TokenUsage
from app.core.config import GeminiTier, ModelPrice


def estimate_cost_usd(
    *, tier: GeminiTier, model: str, usage: TokenUsage, prices: dict[str, ModelPrice]
) -> float | None:
    if tier is GeminiTier.FREE:
        return 0.0
    price = prices.get(model)
    if price is None:
        return None
    # Thinking tokens are billed as output tokens.
    output = usage.output_tokens + usage.thinking_tokens
    return round(
        (usage.input_tokens * price.input_per_million + output * price.output_per_million) / 1e6,
        6,
    )
