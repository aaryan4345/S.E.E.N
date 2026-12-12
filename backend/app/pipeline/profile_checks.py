"""Application-level checks for Phase 5 (AI_PIPELINE.md §5). Pure functions, no I/O.

Problems are short lines naming field paths only (never message content); they feed the
provider's single repair turn, after which the step fails clearly.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from datetime import date

from app.ai.evidence import citation_problems
from app.ai.serialize import PromptMessage
from app.catalog import Catalog
from app.pipeline.profile_schema import (
    MATCH_SLOTS,
    BehaviourExtraction,
    CharacterMatches,
    Observation,
    PersonalityProfile,
    QAReport,
    RoastSet,
    profile_claims,
    profile_prose,
)
from app.pipeline.safety import blocked_categories
from app.pipeline.stat_text import number_problems

# Categories where citing other people's messages is the point (the subject's reactions to them).
_INTERACTIVE = frozenset({"interaction_patterns", "argument_patterns"})
MIN_TEXT_MESSAGES = 15


def participant_view(
    messages: Sequence[PromptMessage], participant_id: str, before: int = 3, after: int = 1
) -> list[PromptMessage]:
    """The subject's messages plus a few neighbours by others, in order, without duplicates."""
    keep: set[int] = set()
    for i, message in enumerate(messages):
        if message.participant_id == participant_id:
            keep.update(range(max(0, i - before), min(len(messages), i + after + 1)))
    return [messages[i] for i in sorted(keep)]


def text_message_count(messages: Iterable[PromptMessage], participant_id: str) -> int:
    return sum(1 for m in messages if m.participant_id == participant_id and m.kind == "text")


def _ref_problems(field: str, cited: Iterable[str], valid: set[str], noun: str) -> list[str]:
    unknown = sorted({c for c in cited if c not in valid})
    return [f"- {field}: cites {noun} IDs that do not exist: {unknown[:10]}"] if unknown else []


def validate_observations(
    result: BehaviourExtraction,
    visible_ids: set[str],
    authors: dict[str, str | None],
    participant_id: str,
) -> list[str]:
    problems: list[str] = []
    ids = [o.id for o in result.observations]
    if len(ids) != len(set(ids)):
        problems.append("- observations: observation IDs must be unique")
    for i, obs in enumerate(result.observations):
        problems += citation_problems(f"observations.{i}.message_ids", obs.message_ids, visible_ids)
        own = sum(1 for m in obs.message_ids if authors.get(m) == participant_id)
        if own == 0:
            problems.append(
                f"- observations.{i}: cites no message written by the subject; cite at least one"
            )
        elif obs.category not in _INTERACTIVE and own * 2 < len(obs.message_ids):
            problems.append(
                f"- observations.{i}: most cited messages are by other people; cite mainly the "
                "subject's own messages"
            )
    return problems


def adjust_frequency(
    observations: Sequence[Observation],
    sent_on: dict[str, date],
    authors: dict[str, str | None],
    participant_id: str,
) -> tuple[list[Observation], list[str]]:
    """Downgrade 'recurring'/'constant' claims whose own evidence spans fewer than two days."""
    adjusted: list[Observation] = []
    notes: list[str] = []
    for obs in observations:
        own = [m for m in obs.message_ids if authors.get(m) == participant_id]
        days = {sent_on[m] for m in own if m in sent_on}
        if obs.frequency in ("recurring", "constant") and len(days) < 2:
            new = "occasional" if len(own) >= 2 else "one_off"
            adjusted.append(obs.model_copy(update={"frequency": new}))
            notes.append(f"{obs.id}: frequency {obs.frequency} -> {new} (evidence from one day)")
        else:
            adjusted.append(obs)
    return adjusted, notes


def validate_qa(report: QAReport, expected_ids: Sequence[str]) -> list[str]:
    got = [v.id for v in report.verdicts]
    problems: list[str] = []
    if len(got) != len(set(got)):
        problems.append("- verdicts: each item ID must appear exactly once")
    missing = [i for i in expected_ids if i not in got]
    extra = sorted(set(got) - set(expected_ids))
    if missing:
        problems.append(f"- verdicts: missing verdicts for {missing[:15]}")
    if extra:
        problems.append(f"- verdicts: verdicts for IDs that were not given: {extra[:15]}")
    return problems


def validate_profile(
    profile: PersonalityProfile, observation_ids: set[str], stats: set[str]
) -> list[str]:
    problems: list[str] = []
    for path, cited in profile_claims(profile):
        problems += _ref_problems(f"{path}.observation_ids", cited, observation_ids, "observation")
    problems += number_problems(profile_prose(profile), stats)
    return problems


def validate_matches(
    result: CharacterMatches, observation_ids: set[str], catalog: Catalog
) -> list[str]:
    problems: list[str] = []
    slots = [m.slot for m in result.matches]
    if sorted(slots) != sorted(MATCH_SLOTS):
        problems.append(f"- matches: need exactly one match per slot {list(MATCH_SLOTS)}")
    characters = catalog.by_id()
    chosen = [m.character_id for m in result.matches]
    if len(chosen) != len(set(chosen)):
        problems.append("- matches: all five characters must be different")
    texts: list[tuple[str, str]] = []
    for i, match in enumerate(result.matches):
        character = characters.get(match.character_id)
        if character is None:
            problems.append(f"- matches.{i}.character_id: not a catalogue id")
        elif match.slot == "villain" and not character.villain:
            problems.append(f"- matches.{i}: the villain slot needs a character marked villain")
        claims = [*match.similarities, *match.differences]
        for j, claim in enumerate(claims):
            problems += _ref_problems(
                f"matches.{i}.claims.{j}", claim.observation_ids, observation_ids, "observation"
            )
            texts.append((f"matches.{i}.claims.{j}", claim.text))
        texts.append((f"matches.{i}.headline", match.headline))
    problems += number_problems(texts, set())
    return problems


def validate_roasts(result: RoastSet, observation_ids: set[str]) -> list[str]:
    problems: list[str] = []
    ids = [r.id for r in result.roasts]
    if len(ids) != len(set(ids)):
        problems.append("- roasts: roast IDs must be unique")
    for i, roast in enumerate(result.roasts):
        problems += _ref_problems(
            f"roasts.{i}.observation_ids", roast.observation_ids, observation_ids, "observation"
        )
        blocked = blocked_categories(roast.text)
        if blocked:
            problems.append(
                f"- roasts.{i}: touches a forbidden subject ({', '.join(blocked)}); replace it "
                "with a roast about a behaviour in the chat"
            )
    problems += number_problems(
        ((f"roasts.{i}", r.text) for i, r in enumerate(result.roasts)), set()
    )
    return problems
