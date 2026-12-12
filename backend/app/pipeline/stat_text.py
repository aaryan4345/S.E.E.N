"""Numbers in generated prose come from Python, never from the model (rule 3).

Prompts give the model a list of measured statistics by key. Prose may refer to one only as a
``{{key}}`` placeholder; any other digit is rejected (one repair turn, then the step fails).
After validation, placeholders are replaced with the measured, formatted values.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any

from app.analytics.models import ChatAnalytics, ParticipantStats

PLACEHOLDER = re.compile(r"\{\{\s*([a-z_]+)\s*\}\}")
_DIGIT = re.compile(r"\d")


def _minutes(value: float) -> str:
    if value < 1:
        return "under a minute"
    if value < 60:
        n = round(value)
        return f"{n} minute{'s' if n != 1 else ''}"
    hours = round(value / 60, 1)
    return f"{hours:g} hour{'s' if hours != 1 else ''}"


def participant_stats(analytics: ChatAnalytics, participant_id: str) -> ParticipantStats | None:
    return next((p for p in analytics.participants if p.id == participant_id), None)


def stat_values(analytics: ChatAnalytics, participant_id: str) -> dict[str, str]:
    """Measured values a profile may cite, formatted for prose. Missing values are left out."""
    p = participant_stats(analytics, participant_id)
    if p is None:
        return {}
    values = {
        "messages": f"{p.messages:,}",
        "share_of_messages": f"{round(p.share * 100)}%",
        "words": f"{p.words:,}",
        "words_per_message": f"{p.avg_words:g}",
        "media_shared": f"{p.media:,}",
        "questions_asked": f"{p.questions:,}",
        "emoji_used": f"{p.emoji:,}",
        "links_shared": f"{p.links:,}",
        "active_days": f"{p.active_days:,}",
        "conversations_started": f"{p.conversations_started:,}",
        "group_messages": f"{analytics.totals.participant_messages:,}",
        "group_conversations": f"{analytics.totals.conversations:,}",
    }
    if p.median_reply_minutes is not None:
        values["typical_reply_time"] = _minutes(p.median_reply_minutes)
    if p.busiest_hour is not None:
        values["busiest_hour"] = f"{p.busiest_hour:02d}:00"
    return values


def number_problems(texts: Iterable[tuple[str, str]], allowed: set[str]) -> list[str]:
    """Report prose containing raw numbers or unknown placeholders (field paths only)."""
    problems: list[str] = []
    for path, text in texts:
        unknown = sorted({k for k in PLACEHOLDER.findall(text) if k not in allowed})
        if unknown:
            problems.append(f"- {path}: unknown statistic placeholders {unknown}")
        if _DIGIT.search(PLACEHOLDER.sub("", text)):
            problems.append(
                f"- {path}: contains a number. Use a {{{{statistic}}}} placeholder from the "
                "list provided, or rephrase without numbers"
            )
    return problems


def fill(value: Any, values: dict[str, str]) -> Any:
    """Replace placeholders in every string of a JSON-like structure."""
    if isinstance(value, str):
        return PLACEHOLDER.sub(lambda m: values.get(m.group(1), m.group(0)), value)
    if isinstance(value, list):
        return [fill(v, values) for v in value]
    if isinstance(value, dict):
        return {k: fill(v, values) for k, v in value.items()}
    return value


def describe_stats(values: dict[str, str]) -> str:
    """The statistics list shown to the model (keys and values, one per line)."""
    return "\n".join(f"- {{{{{key}}}}} = {value}" for key, value in values.items())
