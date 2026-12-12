"""Split a chat into chronological chunks sized by estimated tokens, with overlap.

- Token estimate: serialised line length / ``CHARS_PER_TOKEN`` (calibrated on mixed
  English/Hinglish/Devanagari JSON lines; Devanagari is costlier per character, so we count it
  double). Conservative on purpose.
- Boundaries prefer the longest silence inside the last ``BOUNDARY_WINDOW`` share of a chunk, so
  conversations aren't cut mid-flow.
- Each chunk after the first starts with ``overlap`` messages from the previous chunk, marked as
  context so cross-boundary jokes stay visible without being analysed twice.
- Nothing is dropped: every message belongs to exactly one chunk's primary range.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from app.ai.serialize import PromptMessage

CHARS_PER_TOKEN = 3.0
LINE_OVERHEAD_TOKENS = 4
BOUNDARY_WINDOW = 0.15


@dataclass(frozen=True)
class Chunk:
    index: int
    context: list[PromptMessage]  # overlap from the previous chunk (already analysed there)
    messages: list[PromptMessage]  # this chunk's own messages

    @property
    def first_id(self) -> str:
        return self.messages[0].id

    @property
    def last_id(self) -> str:
        return self.messages[-1].id


def estimate_tokens(message: PromptMessage) -> int:
    heavy = sum(1 for ch in message.text if ord(ch) > 0x7F)
    chars = len(message.text) + heavy + 40  # id/time/participant keys
    return int(chars / CHARS_PER_TOKEN) + LINE_OVERHEAD_TOKENS


def chunk_messages(
    messages: Sequence[PromptMessage], *, max_tokens: int, overlap: int
) -> list[Chunk]:
    if not messages:
        return []
    costs = [estimate_tokens(m) for m in messages]
    chunks: list[Chunk] = []
    start = 0
    while start < len(messages):
        budget = max_tokens - (sum(costs[max(0, start - overlap) : start]) if start else 0)
        end = start
        used = 0
        while end < len(messages) and (used + costs[end] <= budget or end == start):
            used += costs[end]
            end += 1
        if end < len(messages):
            end = _best_boundary(messages, start, end)
        context = list(messages[max(0, start - overlap) : start]) if start else []
        chunks.append(Chunk(len(chunks), context, list(messages[start:end])))
        start = end
    return chunks


def _best_boundary(messages: Sequence[PromptMessage], start: int, end: int) -> int:
    """Pick the split point (exclusive end) after the longest silence near the chunk's end."""
    window_start = max(start + 1, end - max(1, int((end - start) * BOUNDARY_WINDOW)))
    best, best_gap = end, -1.0
    for i in range(window_start, end):
        gap = (messages[i].sent_at - messages[i - 1].sent_at).total_seconds()
        if gap > best_gap:
            best, best_gap = i, gap
    return best
