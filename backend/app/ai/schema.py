"""The JSON schema sent to Gemini for structured output.

Gemini compiles the response schema into a decoding constraint and rejects schemas whose
length/count limits make that constraint too large ("too many states for serving"; verified live
for the conversation-intelligence schema). Those limits are therefore removed from the copy sent
to Gemini only. They are NOT relaxed: every response is re-validated against the full Pydantic
model, and a violation goes through the normal repair turn and then fails the call.
ID patterns and all other constraints are kept.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

SERVER_SIDE_ONLY_KEYS = frozenset({"maxLength", "maxItems"})


def serving_schema(model: type[BaseModel]) -> dict[str, Any]:
    return {
        k: _strip(v) for k, v in model.model_json_schema().items() if k not in SERVER_SIDE_ONLY_KEYS
    }


def _strip(node: Any) -> Any:
    if isinstance(node, dict):
        return {k: _strip(v) for k, v in node.items() if k not in SERVER_SIDE_ONLY_KEYS}
    if isinstance(node, list):
        return [_strip(v) for v in node]
    return node
