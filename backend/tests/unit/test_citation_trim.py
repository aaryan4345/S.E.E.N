from __future__ import annotations

from app.pipeline.group import _checks
from app.pipeline.group_schema import GroupAnalysis, GroupClaim


def test_over_citation_keeps_the_first_eight_distinct_ids() -> None:
    ids = ["m1", "m2", "m2", *[f"m{i}" for i in range(3, 14)]]
    claim = GroupClaim.model_validate({"title": "T", "text": "Plans together.", "message_ids": ids})
    assert claim.message_ids == [f"m{i}" for i in range(1, 9)]


def test_a_valid_citation_list_is_unchanged() -> None:
    claim = GroupClaim.model_validate({"title": "T", "text": "x", "message_ids": ["m4", "m2"]})
    assert claim.message_ids == ["m4", "m2"]


def test_the_language_check_names_the_words_to_rewrite() -> None:
    claim = GroupClaim.model_validate(
        {"title": "The leader", "text": "Clearly has high status here.", "message_ids": ["m1"]}
    )
    result = GroupAnalysis(
        archetype="The planning room",
        overview=claim,
        dynamics=[],
        collective_humour=[],
        roles=[],
        awards=[],
        uncertainties=[],
    )
    assert _checks(GroupAnalysis, {"m1"}, {"p1"})(result) == [
        "- analysis: contains prohibited relationship or hierarchy language (high status, leader); "
        "rephrase without these words"
    ]


def test_status_is_only_blocked_in_its_social_sense() -> None:
    from app.pipeline.group import _FORBIDDEN

    assert _FORBIDDEN.search("They post a status update before every trip.") is None
    assert _FORBIDDEN.search("Social status matters to them.")
    assert _FORBIDDEN.search("the low-status member")
    assert _FORBIDDEN.search("They regroup after a couple of days.") is None
    assert _FORBIDDEN.search("They crush every deadline.") is None
    assert _FORBIDDEN.search("They have a crush on each other.")
