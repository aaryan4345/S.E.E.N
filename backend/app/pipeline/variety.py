"""Keep labels varied across the people in one chat.

Profiles and character matches are generated one person at a time, so without help the model
gives many people the same character or near-identical archetypes ("The Pragmatic Logistics
Coordinator" five times). Before each call, Python counts what other people in the chat already
have; labels at the cap are withheld from the prompt and rejected by the output checks.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Sequence
from typing import Protocol

# A character, or a word in an archetype, may be given to at most this many people per chat.
ROLE_CAP = 2
# Very large groups can use up the catalogue; the least-used characters are then allowed again
# so matching never becomes impossible.
MIN_CHARACTER_POOL = 10

_PLURAL_ENDINGS = ("ors", "ers", "ists", "ians", "ants", "ents")
_STOPWORDS = {"the", "a", "an", "of", "and", "in", "on", "for", "to", "with", "group", "chat"}


def label_words(label: str) -> set[str]:
    """Content words of a label, lower-cased, possessives and simple plurals removed."""
    words: set[str] = set()
    for word in re.findall(r"[a-z]+", re.sub(r"['\u2019]s\b", "", label.lower())):
        if word.endswith(_PLURAL_ENDINGS):  # "coordinators" -> "coordinator", not "chaos"
            word = word[:-1]
        if word not in _STOPWORDS and len(word) > 1:
            words.add(word)
    return words


def used_up_words(labels_by_person: Iterable[Iterable[str]], cap: int = ROLE_CAP) -> set[str]:
    """Words already used in the labels of ``cap`` or more other people."""
    counts: Counter[str] = Counter()
    for labels in labels_by_person:
        counts.update(set().union(*(label_words(label) for label in labels)))
    return {word for word, n in counts.items() if n >= cap}


def archetype_problems(archetype: str, used_up: set[str]) -> list[str]:
    repeated = sorted(label_words(archetype) & used_up)
    if not repeated:
        return []
    return [
        f"- archetype: {', '.join(repeated)} already describe{'s' if len(repeated) == 1 else ''} "
        f"other people in this chat; choose words that are not in <used_words>"
    ]


class _Character(Protocol):
    @property
    def id(self) -> str: ...
    @property
    def villain(self) -> bool: ...


def character_usage(characters_by_person: Iterable[Iterable[str]]) -> Counter[str]:
    """How many other people already have each character (each person counted once)."""
    usage: Counter[str] = Counter()
    for characters in characters_by_person:
        usage.update(set(characters))
    return usage


def available_characters[C: _Character](
    catalogue: Sequence[C], usage: Counter[str], cap: int = ROLE_CAP
) -> list[C]:
    """Characters given to fewer than ``cap`` people, topped up with the least-used ones when a
    large group has used up the catalogue (always at least one villain)."""
    allowed = [c for c in catalogue if usage[c.id] < cap]
    by_use = sorted(catalogue, key=lambda c: (usage[c.id], c.id))
    if not any(c.villain for c in allowed):
        allowed.append(next(c for c in by_use if c.villain))
    for character in by_use:
        if len(allowed) >= MIN_CHARACTER_POOL:
            break
        if character not in allowed:
            allowed.append(character)
    return allowed


def character_problems(chosen: Iterable[str], allowed_ids: set[str]) -> list[str]:
    taken = sorted(set(chosen) - allowed_ids)
    if not taken:
        return []
    return [
        f"- matches: {', '.join(taken)} already matched to other people in this chat; "
        "choose only characters listed in <catalogue>"
    ]
