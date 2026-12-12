"""Emoji extraction without third-party data files.

Matches whole emoji sequences: flags (regional-indicator pairs), keycaps, skin-tone modifiers,
variation selectors and ZWJ sequences (families, professions), so each counts as one emoji.
"""

from __future__ import annotations

import re

_PICTO = (
    "\U0001f000-\U0001faff"  # pictographs, emoticons, transport, symbols & pictographs ext.
    "☀-➿"  # misc symbols, dingbats
    "⌀-⏿"  # misc technical
    "⬀-⯿"  # arrows/stars
    "←-⇿"  # arrows (emoji only with FE0F)
    "〰〽㊗㊙©®‼⁉™ℹⓂ"
)
_MOD = "\U0001f3fb-\U0001f3ff"  # skin tones
_ELEMENT = rf"[{_PICTO}][{_MOD}]?️?"
EMOJI_RE = re.compile(
    r"[\U0001f1e6-\U0001f1ff]{2}"  # flags
    r"|[0-9#*]️?⃣"  # keycaps
    rf"|{_ELEMENT}(?:‍{_ELEMENT})*"
)
# Code points matched above that are plain text unless followed by FE0F.
_TEXT_DEFAULT = frozenset("©®‼⁉™ℹⓂ") | frozenset(chr(c) for c in range(0x2190, 0x2200))
_VS16 = "️"
_ZWJ = "‍"
_KEYCAP = "⃣"


def extract_emoji(text: str) -> list[str]:
    found: list[str] = []
    for match in EMOJI_RE.finditer(text):
        token = match.group(0)
        if token in _TEXT_DEFAULT:  # e.g. a plain arrow or copyright sign
            continue
        found.append(canonical_emoji(token))
    return found


def canonical_emoji(token: str) -> str:
    """One spelling per emoji: a heart with or without FE0F becomes the emoji-style heart."""
    bare = token.replace(_VS16, "")
    if bare.endswith(_KEYCAP):
        return bare[0] + _VS16 + _KEYCAP
    parts = []
    for element in bare.split(_ZWJ):
        if len(element) == 1 and ord(element) < 0x10000:
            element += _VS16
        parts.append(element)
    return _ZWJ.join(parts)
