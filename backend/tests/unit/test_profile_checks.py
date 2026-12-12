"""Phase 5 application-level validation: exact, deterministic checks (no AI)."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from app.ai.serialize import PromptMessage
from app.analytics.compute import compute_analytics
from app.analytics.models import AnalyticsMessage
from app.catalog import load_catalog
from app.pipeline.profile_checks import (
    adjust_frequency,
    participant_view,
    validate_matches,
    validate_observations,
    validate_qa,
    validate_roasts,
)
from app.pipeline.profile_config import (
    AnalysisConfig,
    matches_hash,
    profile_hash,
    roasts_hash,
)
from app.pipeline.profile_schema import (
    BehaviourExtraction,
    CharacterMatches,
    Observation,
    QAReport,
    RoastSet,
)
from app.pipeline.safety import blocked_categories
from app.pipeline.stat_text import fill, number_problems, stat_values

T0 = datetime(2025, 1, 6, 9)


def msg(i: int, who: str | None, day: int = 0) -> PromptMessage:
    return PromptMessage(
        id=f"m{i}",
        sent_at=T0 + timedelta(days=day, minutes=i),
        participant_id=who,
        kind="text",
        text="x",
    )


def obs(**overrides: Any) -> Observation:
    values: dict[str, Any] = {
        "id": "o1",
        "category": "conversation_habits",
        "title": "Plans the outings",
        "observation": "Proposes where to meet.",
        "explanation": "Nobody else does.",
        "context": "Weekends.",
        "frequency": "recurring",
        "message_ids": ["m1", "m3"],
        "evidence_strength": "moderate",
        "confidence": "medium",
        "alternative_interpretation": "They may simply be free most often.",
    }
    values.update(overrides)
    return Observation.model_validate(values)


# --- participant view -------------------------------------------------------------------------


def test_participant_view_keeps_subject_messages_with_neighbours_once() -> None:
    messages = [msg(i, "p1" if i in (4, 5) else "p2") for i in range(10)]
    view = participant_view(messages, "p1", before=2, after=1)
    assert [m.id for m in view] == ["m2", "m3", "m4", "m5", "m6"]


# --- observations -----------------------------------------------------------------------------


def test_observation_checks() -> None:
    authors: dict[str, str | None] = {"m1": "p1", "m2": "p2", "m3": "p2", "m4": "p2"}
    visible = set(authors)
    good = BehaviourExtraction(observations=[obs(message_ids=["m1", "m2"])], uncertainties=[])
    assert validate_observations(good, visible, authors, "p1") == []

    unknown = BehaviourExtraction(observations=[obs(message_ids=["m1", "m99"])], uncertainties=[])
    assert "m99" in validate_observations(unknown, visible, authors, "p1")[0]

    nobody = BehaviourExtraction(observations=[obs(message_ids=["m2"])], uncertainties=[])
    assert (
        "no message written by the subject"
        in validate_observations(nobody, visible, authors, "p1")[0]
    )

    mostly_others = obs(message_ids=["m1", "m2", "m3", "m4"])
    problems = validate_observations(
        BehaviourExtraction(observations=[mostly_others], uncertainties=[]), visible, authors, "p1"
    )
    assert "most cited messages" in problems[0]
    # ...but reacting to others is the point of interaction patterns.
    interactive = mostly_others.model_copy(update={"category": "interaction_patterns"})
    assert (
        validate_observations(
            BehaviourExtraction(observations=[interactive], uncertainties=[]),
            visible,
            authors,
            "p1",
        )
        == []
    )

    twice = BehaviourExtraction(observations=[obs(), obs(message_ids=["m1"])], uncertainties=[])
    assert any("unique" in p for p in validate_observations(twice, visible, authors, "p1"))


def test_one_day_habits_are_downgraded_not_trusted() -> None:
    authors: dict[str, str | None] = {"m1": "p1", "m2": "p1", "m3": "p1", "m4": "p2"}
    sent_on = {"m1": T0.date(), "m2": T0.date(), "m3": (T0 + timedelta(days=3)).date()}
    sent_on["m4"] = (T0 + timedelta(days=5)).date()
    same_day = obs(id="o1", message_ids=["m1", "m2", "m4"])  # other person's day doesn't count
    single = obs(id="o2", frequency="constant", message_ids=["m1"])
    spread = obs(id="o3", message_ids=["m1", "m3"])
    adjusted, notes = adjust_frequency([same_day, single, spread], sent_on, authors, "p1")
    assert [o.frequency for o in adjusted] == ["occasional", "one_off", "recurring"]
    assert len(notes) == 2


def test_qa_must_judge_every_item_exactly_once() -> None:
    def report(*ids: str) -> QAReport:
        return QAReport.model_validate(
            {"verdicts": [{"id": i, "verdict": "VALID", "reason": "ok"} for i in ids]}
        )

    assert validate_qa(report("o1", "o2"), ["o1", "o2"]) == []
    assert "missing" in validate_qa(report("o1"), ["o1", "o2"])[0]
    assert "not given" in validate_qa(report("o1", "o2", "o3"), ["o1", "o2"])[0]
    assert "exactly once" in validate_qa(report("o1", "o1", "o2"), ["o1", "o2"])[0]


# --- numbers come from Python -----------------------------------------------------------------


def test_numbers_only_via_known_placeholders() -> None:
    allowed = {"messages", "typical_reply_time"}
    assert number_problems([("a", "Sent {{messages}} messages")], allowed) == []
    assert "contains a number" in number_problems([("a", "Sent 412 messages")], allowed)[0]
    assert "unknown" in number_problems([("a", "{{made_up}}")], allowed)[0]
    filled = fill(
        {"x": ["Sent {{messages}}, replies in {{ typical_reply_time }}"]},
        {"messages": "1,204", "typical_reply_time": "3 minutes"},
    )
    assert filled == {"x": ["Sent 1,204, replies in 3 minutes"]}


def test_stat_values_are_measured_and_formatted() -> None:
    rows = [
        AnalyticsMessage(
            ordinal=i,
            sent_at=T0 + timedelta(minutes=5 * i),
            participant="p1" if i % 2 == 0 else "p2",
            kind="text",
            text="hello there?",
            is_edited=False,
        )
        for i in range(10)
    ]
    analytics = compute_analytics(rows, ["p1", "p2"])
    values = stat_values(analytics, "p1")
    assert values["messages"] == "5"
    assert values["share_of_messages"] == "50%"
    assert values["questions_asked"] == "5"
    assert values["typical_reply_time"] == "5 minutes"
    assert values["group_messages"] == "10"
    assert stat_values(analytics, "p9") == {}


# --- character matches ------------------------------------------------------------------------


def matches(**slots: str) -> CharacterMatches:
    claim = {"text": "Both plan everything.", "observation_ids": ["o1"]}
    return CharacterMatches.model_validate(
        {
            "matches": [
                {
                    "slot": slot,
                    "character_id": character,
                    "fit": "strong",
                    "headline": "Organised chaos",
                    "similarities": [claim],
                    "differences": [claim],
                }
                for slot, character in slots.items()
            ]
        }
    )


def test_character_matches_are_validated_against_the_catalogue() -> None:
    catalog = load_catalog()
    ok = matches(
        best="leslie_knope",
        second="monica_geller",
        funniest="dwight_schrute",
        villain="loki",
        contrast="ron_swanson",
    )
    assert validate_matches(ok, {"o1"}, catalog) == []

    not_villain = matches(
        best="leslie_knope",
        second="monica_geller",
        funniest="dwight_schrute",
        villain="ron_weasley",
        contrast="ron_swanson",
    )
    assert any("villain" in p for p in validate_matches(not_villain, {"o1"}, catalog))

    invented = matches(
        best="captain_made_up",
        second="monica_geller",
        funniest="dwight_schrute",
        villain="loki",
        contrast="ron_swanson",
    )
    assert any("not a catalogue id" in p for p in validate_matches(invented, {"o1"}, catalog))

    repeated = matches(
        best="loki",
        second="monica_geller",
        funniest="dwight_schrute",
        villain="loki",
        contrast="ron_swanson",
    )
    assert any("different" in p for p in validate_matches(repeated, {"o1"}, catalog))
    assert any("observation" in p for p in validate_matches(ok, {"o7"}, catalog))


def test_catalogue_is_well_formed() -> None:
    catalog = load_catalog()
    ids = [c.id for c in catalog.characters]
    assert len(ids) == len(set(ids)) >= 50
    assert sum(c.villain for c in catalog.characters) >= 8
    # Names are shown in prose that must contain no digits (numbers come only from Python).
    assert not any(ch.isdigit() for c in catalog.characters for ch in c.name)


# --- roasts and safety ------------------------------------------------------------------------


def roasts(*texts: str) -> RoastSet:
    return RoastSet.model_validate(
        {
            "roasts": [
                {"id": f"r{i + 1}", "category": "humour", "text": t, "observation_ids": ["o1"]}
                for i, t in enumerate(texts)
            ]
        }
    )


def test_roasts_are_filtered_for_forbidden_subjects_and_numbers() -> None:
    assert validate_roasts(roasts("Plans trips like a wedding planner on deadline."), {"o1"}) == []
    assert "forbidden subject" in validate_roasts(roasts("Roasting your weight."), {"o1"})[0]
    assert "contains a number" in validate_roasts(roasts("Sent 400 voice notes."), {"o1"})[0]
    assert "observation" in validate_roasts(roasts("Fine."), {"o9"})[0]


def test_safety_filter_precision() -> None:
    assert blocked_categories("Looks like the kettle broke again, race you to the chai") == []
    assert blocked_categories("So poor at replying") == ["finances"]
    assert blocked_categories("Her girlfriend") == ["sexuality or romance"]
    assert blocked_categories("Too MOTI to move") == ["appearance or body"]


# --- configuration independence ---------------------------------------------------------------


def test_roast_level_does_not_change_profile_or_match_keys() -> None:
    high, light = AnalysisConfig(), AnalysisConfig(roast="light")
    assert profile_hash(high) == profile_hash(light)
    assert matches_hash(high) == matches_hash(light)
    assert roasts_hash(high, 0) != roasts_hash(light, 0) != roasts_hash(light, 1)
    assert profile_hash(AnalysisConfig(tone="analytical")) != profile_hash(high)
