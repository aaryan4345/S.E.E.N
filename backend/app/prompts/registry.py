"""Prompt registry.

Prompts live next to this module as ``<name>_v<N>.md``: a small front-matter header, a
``## System`` section and a ``## Task`` template (``$placeholders``, ``string.Template`` syntax).
Every system instruction is prefixed with the shared preamble ``_preamble_v<P>.md`` (untrusted
data, English-only, evidence and content rules).

Released files are immutable: ``RELEASED.json`` pins their SHA-256 and a test fails if one
changes. To change a prompt, add ``<name>_v<N+1>.md``, pin it, and bump ``ACTIVE``. The
(name, version) pair is part of every cache key.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from string import Template

PROMPTS_DIR = Path(__file__).resolve().parent

# Version used for new work, per prompt name.
ACTIVE: dict[str, int] = {
    "smoke_summary": 1,
    "conversation_intelligence": 1,
    "conversation_merge": 1,
    "behaviour": 2,
    "behaviour_merge": 2,
    "claim_qa": 2,
    "personality": 3,
    "character_match": 3,
    "roasts": 2,
    "group_analysis": 4,
    "pair_analysis": 3,
    "group_claim_qa": 2,
    "universe_creation": 1,
    "universe_claim_qa": 1,
    "wrapped_narrative": 1,
    "ask": 1,
}

_FRONT_MATTER = re.compile(r"\A---\n(?P<head>.*?)\n---\n", re.DOTALL)
_SECTION = re.compile(r"^## (System|Task)\s*$", re.MULTILINE)


class PromptError(RuntimeError):
    pass


@dataclass(frozen=True)
class Prompt:
    name: str
    version: int
    preamble_version: int
    system: str
    template: Template

    @property
    def placeholders(self) -> set[str]:
        return set(self.template.get_identifiers())

    def render(self, **values: str) -> str:
        missing = self.placeholders - values.keys()
        extra = values.keys() - self.placeholders
        if missing or extra:
            raise PromptError(
                f"{self.name}_v{self.version}: missing {sorted(missing)}, "
                f"unexpected {sorted(extra)}"
            )
        # Values are inserted once and never re-scanned, so "$" inside chat text is harmless.
        return self.template.substitute(values)


def _parse_front_matter(text: str, filename: str) -> tuple[dict[str, str], str]:
    match = _FRONT_MATTER.match(text)
    if not match:
        raise PromptError(f"{filename}: missing front matter")
    head: dict[str, str] = {}
    for line in match["head"].splitlines():
        key, sep, value = line.partition(":")
        if not sep:
            raise PromptError(f"{filename}: bad front-matter line")
        head[key.strip()] = value.strip()
    return head, text[match.end() :]


@cache
def load_preamble(version: int) -> str:
    path = PROMPTS_DIR / f"_preamble_v{version}.md"
    if not path.is_file():
        raise PromptError(f"preamble v{version} not found")
    return path.read_text(encoding="utf-8").strip()


@cache
def load_prompt(name: str, version: int | None = None) -> Prompt:
    if version is None:
        if name not in ACTIVE:
            raise PromptError(f"unknown prompt {name!r}")
        version = ACTIVE[name]
    filename = f"{name}_v{version}.md"
    path = PROMPTS_DIR / filename
    if not path.is_file():
        raise PromptError(f"{filename} not found")
    head, body = _parse_front_matter(path.read_text(encoding="utf-8"), filename)
    if head.get("name") != name or head.get("version") != str(version):
        raise PromptError(f"{filename}: front matter name/version mismatch")
    parts = _SECTION.split(body)
    # parts: [before, "System", system_text, "Task", task_text]
    if len(parts) != 5 or parts[1] != "System" or parts[3] != "Task":
        raise PromptError(f"{filename}: expected '## System' then '## Task' sections")
    preamble_version = int(head.get("preamble", "1"))
    system = load_preamble(preamble_version) + "\n\nTASK-SPECIFIC INSTRUCTIONS\n" + parts[2].strip()
    return Prompt(
        name=name,
        version=version,
        preamble_version=preamble_version,
        system=system,
        template=Template(parts[4].strip()),
    )


def prompt_files() -> list[Path]:
    return sorted(PROMPTS_DIR.glob("*.md"))
