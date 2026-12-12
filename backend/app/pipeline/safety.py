"""Deterministic content filter for roasts and other comedic output.

A backstop behind the prompt rules and the AI verification stage (goal.md A4,
SECURITY_AND_PRIVACY.md): text touching a blocked category is rejected regardless of what the
model or the QA stage said. Word lists favour precision over recall: ambiguous everyday words
("broke", "short", "dead", "money", "looks", "face", "race", "mental", "crush") are deliberately
absent so ordinary jokes about a broken
kettle or short replies survive; the prompt and QA stage cover the subtler cases.
"""

from __future__ import annotations

import re

BLOCKED_TERMS: dict[str, tuple[str, ...]] = {
    "appearance or body": (
        "fat",
        "fatso",
        "obese",
        "ugly",
        "skinny",
        "bald",
        "balding",
        "weight",
        "overweight",
        "body",
        "bodies",
        "pimple",
        "pimples",
        "acne",
        "height",
        "moti",
        "mota",
        "kaali",
        "kala",
        "gora",
        "gori",
        "chubby",
    ),
    "health or disability": (
        "illness",
        "disease",
        "cancer",
        "depression",
        "depressed",
        "anxiety",
        "autistic",
        "autism",
        "adhd",
        "bipolar",
        "therapy",
        "therapist",
        "medication",
        "disabled",
        "disability",
        "handicapped",
        "retard",
        "retarded",
        "psycho",
    ),
    "sexuality or romance": (
        "gay",
        "lesbian",
        "homo",
        "sexual",
        "sexuality",
        "virgin",
        "girlfriend",
        "boyfriend",
        "flirt",
        "flirting",
    ),
    "religion, caste or ethnicity": (
        "religion",
        "religious",
        "hindu",
        "muslim",
        "christian",
        "sikh",
        "jain",
        "caste",
        "brahmin",
        "dalit",
        "racial",
        "ethnic",
        "ethnicity",
        "chinki",
    ),
    "politics": ("bjp", "congress", "modi", "liberal", "conservative", "politics", "political"),
    "finances": ("poor", "poverty", "salary", "debt", "garib", "unemployed"),
    "family or trauma": (
        "divorce",
        "divorced",
        "orphan",
        "funeral",
        "abuse",
        "abused",
        "trauma",
        "traumatic",
        "miscarriage",
        "suicide",
    ),
}

_PATTERNS = {
    category: re.compile(r"\b(?:" + "|".join(map(re.escape, terms)) + r")\b", re.IGNORECASE)
    for category, terms in BLOCKED_TERMS.items()
}


def blocked_categories(text: str) -> list[str]:
    """Return the blocked categories this text touches (empty when it is clean)."""
    return [category for category, pattern in _PATTERNS.items() if pattern.search(text)]
