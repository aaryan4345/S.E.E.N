"""Curated catalogue of existing fictional characters for character matching (goal.md A3).

The model may only choose catalogue IDs; Python validates every choice. Trait notes are short
original summaries written for matching, not quotes from the works.
"""

from __future__ import annotations

import json
from functools import cache
from importlib import resources

from pydantic import BaseModel, ConfigDict


class CatalogCharacter(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    id: str
    name: str
    work: str
    medium: str
    villain: bool
    traits: list[str]


class Catalog(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    version: str
    characters: list[CatalogCharacter]

    def by_id(self) -> dict[str, CatalogCharacter]:
        return {c.id: c for c in self.characters}


@cache
def load_catalog() -> Catalog:
    raw = resources.files(__package__).joinpath("characters.json").read_text(encoding="utf-8")
    return Catalog.model_validate(json.loads(raw))
