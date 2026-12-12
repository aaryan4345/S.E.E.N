from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from app.pipeline.variety import (
    MIN_CHARACTER_POOL,
    archetype_problems,
    available_characters,
    character_problems,
    character_usage,
    label_words,
    used_up_words,
)


@dataclass(frozen=True)
class Char:
    id: str
    villain: bool = False


def test_label_words_ignore_filler_possessives_and_plurals() -> None:
    assert label_words("The Group's Pragmatic Logistics Coordinator") == {
        "pragmatic",
        "logistics",
        "coordinator",
    }
    assert label_words("The Coordinators of Chaos") == {"coordinator", "chaos"}


def test_a_word_is_used_up_once_two_other_people_have_it() -> None:
    others = [
        ["The Pragmatic Logistics Coordinator"],
        ["The Pragmatic Coordinator"],
        ["The Theatrical Navigator"],
    ]
    used_up = used_up_words(others)
    assert used_up == {"pragmatic", "coordinator"}
    assert archetype_problems("The Calm Coordinator", used_up)
    assert archetype_problems("The Theatrical Archivist", used_up) == []


def test_one_person_with_two_versions_counts_once() -> None:
    assert used_up_words([["The Quiet Planner", "The Loud Planner"]]) == set()


def test_characters_given_to_two_people_are_withheld() -> None:
    catalogue = [Char(f"c{i}") for i in range(20)] + [Char("v1", True), Char("v2", True)]
    usage = character_usage([["c0", "c1", "v1"], ["c0", "v1"], ["c1"]])
    assert usage == Counter({"c0": 2, "v1": 2, "c1": 2})
    allowed = {c.id for c in available_characters(catalogue, usage)}
    assert {"c0", "c1", "v1"}.isdisjoint(allowed)
    assert "v2" in allowed
    assert character_problems(["c0", "c2"], allowed)
    assert character_problems(["c2", "v2"], allowed) == []


def test_a_used_up_catalogue_falls_back_to_the_least_used() -> None:
    catalogue = [Char(f"c{i}") for i in range(12)] + [Char("v1", True), Char("v2", True)]
    usage = Counter({c.id: 2 for c in catalogue})
    usage.update({"c3": 1, "v2": 1})  # c3 and v2 are the most heavily used
    allowed = available_characters(catalogue, usage)
    assert len(allowed) == MIN_CHARACTER_POOL
    assert any(c.villain for c in allowed)
    assert "c3" not in {c.id for c in allowed}
