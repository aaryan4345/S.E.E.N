"""Serialise chat messages for prompts as untrusted, escaped data.

Each message is one compact JSON object per line inside ``<chat_data>``. JSON escaping plus
``<`` → ``\\u003c`` means no message can close the block or forge markup around it.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class PromptMessage:
    id: str  # "m812"
    sent_at: datetime
    participant_id: str | None  # "p3"; None for system notifications
    kind: str
    text: str


def _dumps(obj: object) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def serialise_chat(participants: Mapping[str, str], messages: Iterable[PromptMessage]) -> str:
    """Return the ``<chat_data>`` block: a participant legend, then one message per line."""
    lines = ["<chat_data>", "participants: " + _dumps(dict(participants))]
    for m in messages:
        row: dict[str, object] = {"id": m.id, "t": m.sent_at.strftime("%Y-%m-%d %H:%M")}
        if m.participant_id is None:
            row["sys"] = True
        else:
            row["p"] = m.participant_id
        if m.kind not in ("text", "system"):
            row["k"] = m.kind
        row["x"] = m.text
        lines.append(_dumps(row))
    lines.append("</chat_data>")
    return "\n".join(lines)
