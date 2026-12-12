from __future__ import annotations

import itertools
from datetime import datetime, timedelta

from app.ai.serialize import PromptMessage
from app.pipeline.chunking import chunk_messages, estimate_tokens
from app.pipeline.intelligence import validate_intelligence
from app.pipeline.intelligence_schema import ConversationIntelligence


def messages(n: int, *, silence_at: int | None = None) -> list[PromptMessage]:
    t = datetime(2024, 1, 1, 9)
    out = []
    for i in range(n):
        t += timedelta(hours=30) if i == silence_at else timedelta(minutes=1)
        out.append(PromptMessage(f"m{i}", t, f"p{i % 3 + 1}", "text", "hello there friend " * 3))
    return out


def test_every_message_lands_in_exactly_one_chunk_with_overlap_context() -> None:
    msgs = messages(500)
    chunks = chunk_messages(msgs, max_tokens=2_000, overlap=10)
    assert len(chunks) > 3
    own = [m.id for c in chunks for m in c.messages]
    assert own == [m.id for m in msgs]  # nothing dropped, nothing duplicated
    assert chunks[0].context == []
    for prev, cur in itertools.pairwise(chunks):
        assert [m.id for m in cur.context] == [m.id for m in prev.messages[-10:]]
    for c in chunks:
        cost = sum(estimate_tokens(m) for m in c.context + c.messages)
        assert cost <= 2_000


def test_boundary_prefers_a_long_silence_near_the_end() -> None:
    msgs = messages(200, silence_at=90)
    first = chunk_messages(msgs, max_tokens=sum(estimate_tokens(m) for m in msgs[:100]), overlap=0)[
        0
    ]
    assert first.last_id == "m89"  # split right before the 30-hour gap


def test_small_chat_is_one_chunk_and_empty_is_none() -> None:
    assert len(chunk_messages(messages(20), max_tokens=100_000, overlap=40)) == 1
    assert chunk_messages([], max_tokens=1_000, overlap=5) == []


def test_oversized_single_message_still_gets_its_own_chunk() -> None:
    big = PromptMessage("m0", datetime(2024, 1, 1), "p1", "text", "x" * 50_000)
    chunks = chunk_messages([big, *messages(3)[1:]], max_tokens=2_000, overlap=0)
    assert chunks[0].messages == [big]


def _result(**overrides: object) -> ConversationIntelligence:
    base: dict[str, object] = {
        "overview": "A planning chat.",
        "topics": [{"label": "Trip", "description": "Planning a trip.", "message_ids": ["m1"]}],
        "incidents": [],
        "running_jokes": [],
        "references": [],
        "nicknames": [],
        "traditions": [],
        "interaction_patterns": [],
        "periods": [],
        "uncertainties": [],
    }
    base.update(overrides)
    return ConversationIntelligence.model_validate(base)


def test_validation_catches_unknown_ids_people_and_reversed_periods() -> None:
    valid, people = {"m1", "m2", "m3"}, {"p1", "p2"}
    assert validate_intelligence(_result(), valid, people) == []
    bad = _result(
        topics=[{"label": "T", "description": "D", "message_ids": ["m1", "m9"]}],
        nicknames=[
            {"nickname": "Chotu", "participant_id": "p7", "description": "D", "message_ids": ["m2"]}
        ],
        periods=[
            {"label": "P", "description": "D", "start_message_id": "m3", "end_message_id": "m1"}
        ],
    )
    problems = " ".join(validate_intelligence(bad, valid, people))
    assert "m9" in problems and "p7" in problems and "periods.0" in problems
