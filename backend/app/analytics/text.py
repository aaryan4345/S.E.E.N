"""Tokenising message text for word counts and recurring-phrase detection."""

from __future__ import annotations

import re
import unicodedata

_URL = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
_MENTION = re.compile(r"@⁨?[^\s⁩]+⁩?|@\+?\d[\d ]{6,}")
# Letters/digits plus combining marks: Python's \w excludes Indic vowel signs and viramas, which
# would otherwise split Devanagari words mid-word.
_CHAR = r"(?:[^\W_]|[\u0300-\u036f\u0900-\u0dff])"
_TOKEN = re.compile(rf"{_CHAR}+(?:['\u2019]{_CHAR}+)*", re.UNICODE)

# Function words that make phrases meaningless on their own (English + romanised Hindi).
STOPWORDS = frozenset(
    """
    a an the and or but if so of to in on at for from by with as is am are was were be been being
    it its this that these those i me my we our you your he him his she her they them their what
    which who whom do does did done have has had not no yes ok okay oh ya yeah just like there here
    will would can could should shall may might must than then too very also all any some one
    hai hain h tha thi the ho hoga ka ki ke ko se me mein main mai hum tum aap ye yeh wo woh vo
    to toh bhi na nahi nhi kya kyu kyun haan ha haa aur ek koi kuch sab bas abhi
    """.split()  # noqa: SIM905 - a word block is easier to maintain than a list
)


def normalise(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    text = _URL.sub(" ", text)
    return _MENTION.sub(" ", text)


def tokens(text: str) -> list[str]:
    return [t.lower() for t in _TOKEN.findall(normalise(text))]


def word_count(text: str) -> int:
    return len(_TOKEN.findall(normalise(text)))
