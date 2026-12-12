"""Analysis configuration (goal.md §5) and which cached step each setting affects.

Cache independence (goal.md §8):
- behaviour (observations + verification): per participant only, no configuration;
- personality profile: tone + depth;
- character matches: matching style (+ tone for the write-up);
- roasts: tone + roast level + a regeneration counter, so changing the roast level or asking for
  new roasts never reruns the personality analysis.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

Tone = Literal["analytical", "comedic", "balanced", "unfiltered"]
Depth = Literal["quick", "deep", "extreme"]
RoastLevel = Literal["light", "medium", "high"]
Matching = Literal["accurate", "balanced", "comedic"]


class AnalysisConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    tone: Tone = "unfiltered"
    depth: Depth = "deep"
    roast: RoastLevel = "high"
    character_matching: Matching = "balanced"


DEFAULT_CONFIG = AnalysisConfig()

TONE_INSTRUCTIONS: dict[Tone, str] = {
    "analytical": "precise and measured; observations first, light on jokes.",
    "comedic": "playful and witty throughout, while staying accurate.",
    "balanced": "insightful with a light touch of humour.",
    "unfiltered": (
        "candid and direct, like a sharp friend who has read every message. Candid, not cruel: "
        "no insults, nothing hurtful."
    ),
}
DEPTH_INSTRUCTIONS: dict[Depth, str] = {
    "quick": "short: one narrative paragraph and only the strongest claims per section.",
    "deep": "full: two to four narrative paragraphs and every well-supported section.",
    "extreme": "exhaustive: four paragraphs and every supported claim, including subtle ones.",
}
ROAST_INSTRUCTIONS: dict[RoastLevel, str] = {
    "light": "gentle teasing a grandparent would laugh at.",
    "medium": "proper teasing with a friendly wink.",
    "high": (
        "sharp and specific, the kind that makes the group chat erupt, but still affectionate. "
        "Hit behaviours hard, never the person's worth."
    ),
}
MATCHING_INSTRUCTIONS: dict[Matching, str] = {
    "accurate": "prioritise genuine behavioural similarity over jokes.",
    "balanced": "accurate first, with an eye for matches that are fun to read.",
    "comedic": "favour surprising, funny matches, as long as each similarity is real.",
}


def profile_hash(config: AnalysisConfig) -> str:
    return f"tone={config.tone};depth={config.depth}"


def matches_hash(config: AnalysisConfig) -> str:
    return f"match={config.character_matching};tone={config.tone}"


def roasts_prefix(config: AnalysisConfig) -> str:
    return f"tone={config.tone};roast={config.roast};v"


def roasts_hash(config: AnalysisConfig, variant: int) -> str:
    return f"{roasts_prefix(config)}{variant}"
