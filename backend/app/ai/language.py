"""English-only output check (rule 6).

Generated prose must be English even when the chat is Hindi, Hinglish or mixed. Fields that hold
verbatim material (quotes, names, nicknames) are marked with ``Verbatim`` and skipped.

Two signals, both deterministic:
- **Non-Latin script letters** (Devanagari, Arabic, Cyrillic, CJK, ...) in a prose field.
- **Romanised Hindi** (Hinglish): a prose field where a high share of words are common Hindi
  function words. This is a heuristic; the QA stage (Phase 9) is the second line of defence.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Annotated, Any, Final

from pydantic import BaseModel


class _VerbatimMarker:
    """Annotated metadata marking a string field as verbatim source text (not checked)."""

    def __repr__(self) -> str:
        return "Verbatim"


VERBATIM: Final = _VerbatimMarker()
Verbatim = Annotated[str, VERBATIM]

# Common romanised-Hindi words that are rare as English words. Kept short and unambiguous
# (no "to", "the", "main" etc. that collide with English).
_HINGLISH_WORDS: Final = frozenset(
    [
        "hai",
        "hain",
        "tha",
        "thi",
        "kya",
        "kyun",
        "kyu",
        "nahi",
        "nahin",
        "nhi",
        "hum",
        "tum",
        "aap",
        "mujhe",
        "tujhe",
        "usko",
        "unko",
        "yaar",
        "bhai",
        "accha",
        "acha",
        "achha",
        "haan",
        "haa",
        "bilkul",
        "matlab",
        "kuch",
        "sab",
        "bahut",
        "bohot",
        "bahot",
        "thoda",
        "zyada",
        "jaldi",
        "abhi",
        "kal",
        "aaj",
        "phir",
        "fir",
        "kaise",
        "kaisa",
        "kaisi",
        "kahan",
        "wahan",
        "yahan",
        "isliye",
        "lekin",
        "magar",
        "chalo",
        "chal",
        "karo",
        "kar",
        "raha",
        "rahi",
        "rahe",
        "gaya",
        "gayi",
        "hoga",
        "hogi",
        "tha",
        "karna",
        "karta",
        "karti",
        "bol",
        "bolo",
        "bata",
        "batao",
        "dekh",
        "dekho",
    ]
)
_WORD = re.compile(r"[^\W\d_]+", re.UNICODE)
_MIN_WORDS_FOR_HINGLISH = 6
_HINGLISH_RATIO = 0.25


@dataclass(frozen=True)
class LanguageIssue:
    path: str  # e.g. "observations[2].explanation"
    reason: str  # "non_latin_script" | "romanised_hindi"


def _non_latin_letters(text: str) -> bool:
    for ch in text:
        if ch.isalpha() and ord(ch) > 0x24F:  # beyond Latin Extended-B
            name = unicodedata.name(ch, "")
            if not name.startswith("LATIN"):
                return True
    return False


def _looks_hinglish(text: str) -> bool:
    words = [w.lower() for w in _WORD.findall(text)]
    if len(words) < _MIN_WORDS_FOR_HINGLISH:
        return False
    hits = sum(1 for w in words if w in _HINGLISH_WORDS)
    return hits / len(words) >= _HINGLISH_RATIO


def check_text(text: str) -> str | None:
    if _non_latin_letters(text):
        return "non_latin_script"
    if _looks_hinglish(text):
        return "romanised_hindi"
    return None


def find_language_issues(model: BaseModel) -> list[LanguageIssue]:
    """Walk a validated model and report prose fields that aren't English."""
    issues: list[LanguageIssue] = []
    _walk_model(model, "", issues)
    return issues


def _is_verbatim(metadata: list[Any]) -> bool:
    return any(m is VERBATIM for m in metadata)


def _walk_model(model: BaseModel, prefix: str, issues: list[LanguageIssue]) -> None:
    for name, info in type(model).model_fields.items():
        if _is_verbatim(info.metadata):
            continue
        _walk_value(getattr(model, name), f"{prefix}{name}", issues)


def _walk_value(value: object, path: str, issues: list[LanguageIssue]) -> None:
    if isinstance(value, str):
        reason = check_text(value)
        if reason:
            issues.append(LanguageIssue(path, reason))
    elif isinstance(value, BaseModel):
        _walk_model(value, f"{path}.", issues)
    elif isinstance(value, list | tuple):
        for i, item in enumerate(value):
            _walk_value(item, f"{path}[{i}]", issues)
    elif isinstance(value, dict):
        for key, item in value.items():
            _walk_value(item, f"{path}[{key!r}]", issues)
