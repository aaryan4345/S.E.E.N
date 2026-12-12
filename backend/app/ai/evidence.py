"""Citation checks shared by every AI stage (rule 4: cited IDs must exist)."""

from __future__ import annotations

from collections.abc import Iterable


def unknown_message_ids(cited: Iterable[str], valid: set[str]) -> list[str]:
    """Return cited IDs not present in ``valid``, in first-seen order, without duplicates."""
    seen: set[str] = set()
    unknown: list[str] = []
    for message_id in cited:
        if message_id not in valid and message_id not in seen:
            seen.add(message_id)
            unknown.append(message_id)
    return unknown


def citation_problems(field: str, cited: Iterable[str], valid: set[str]) -> list[str]:
    unknown = unknown_message_ids(cited, valid)
    if not unknown:
        return []
    shown = ", ".join(unknown[:10])
    return [f"- {field}: cites message IDs not present in <chat_data>: {shown}"]
