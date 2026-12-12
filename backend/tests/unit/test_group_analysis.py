"""Pure validation tests for Phase 6 group claims."""

import pytest

from app.jobs.runner import JobError
from app.pipeline.group import _checks, _filter_claims, _qa_check
from app.pipeline.group_schema import (
    ClaimQA,
    ClaimVerdict,
    GroupAnalysis,
    GroupClaim,
    PairAnalysis,
)


def _claim(**overrides: object) -> GroupClaim:
    values: dict[str, object] = {
        "title": "Quick pivots",
        "text": "The chat often moves from a plan to a side topic.",
        "message_ids": ["m1"],
        "participant_ids": ["p1", "p2"],
    }
    values.update(overrides)
    return GroupClaim.model_validate(values)


def test_group_claims_keep_citations_and_participants() -> None:
    result = GroupAnalysis(
        archetype="The lively planning room",
        overview=_claim(title="Group portrait"),
        dynamics=[_claim()],
        collective_humour=[],
        roles=[],
        awards=[],
        uncertainties=[],
    )
    assert _checks(GroupAnalysis, {"m1"}, {"p1", "p2"})(result) == []


def test_pair_claims_reject_unknown_ids_and_forbidden_relationship_language() -> None:
    result = PairAnalysis(
        dynamic=_claim(text="They are in love, based on the chat."),
        similarities=[],
        differences=[],
        collaboration=_claim(title="Shared rhythm"),
    )
    issues = _checks(PairAnalysis, {"m1"}, {"p1", "p2"})(result)
    assert any("prohibited" in issue for issue in issues)


def test_claims_cannot_cite_messages_or_participants_outside_chat() -> None:
    result = GroupAnalysis(
        archetype="The lively planning room",
        overview=_claim(title="Group portrait"),
        dynamics=[_claim(message_ids=["m999"], participant_ids=["p99"])],
        collective_humour=[],
        roles=[],
        awards=[],
        uncertainties=[],
    )
    issues = _checks(GroupAnalysis, {"m1"}, {"p1", "p2"})(result)
    assert any("message IDs" in issue for issue in issues)
    assert any("participant IDs" in issue for issue in issues)


def test_each_conversational_role_must_name_a_cited_participant() -> None:
    result = GroupAnalysis(
        archetype="The lively planning room",
        overview=_claim(title="Group portrait"),
        dynamics=[],
        collective_humour=[],
        roles=[_claim(title="Role without a participant", participant_ids=[])],
        awards=[],
        uncertainties=[],
    )
    issues = _checks(GroupAnalysis, {"m1"}, {"p1", "p2"})(result)
    assert any("roles" in issue for issue in issues)


def test_qa_requires_exactly_one_verdict_per_claim() -> None:
    check = _qa_check({"g0", "g1"})
    incomplete = ClaimQA(verdicts=[ClaimVerdict(id="g0", verdict="VALID", reason="supported")])
    assert check(incomplete)
    complete = ClaimQA(
        verdicts=[
            ClaimVerdict(id="g0", verdict="VALID", reason="supported"),
            ClaimVerdict(id="g1", verdict="WEAK_EVIDENCE", reason="limited support"),
        ]
    )
    assert check(complete) == []


def test_qa_filters_bad_claims_and_labels_weak_evidence() -> None:
    result = GroupAnalysis(
        archetype="The lively planning room",
        overview=_claim(title="Group portrait"),
        dynamics=[_claim(title="Useful pattern"), _claim(title="Unsupported pattern")],
        collective_humour=[],
        roles=[],
        awards=[],
        uncertainties=[],
    )
    verdicts = {
        "g0": ClaimVerdict(id="g0", verdict="VALID", reason="direct support"),
        "g1": ClaimVerdict(id="g1", verdict="WEAK_EVIDENCE", reason="one example"),
        "g2": ClaimVerdict(id="g2", verdict="UNSUPPORTED", reason="no support"),
    }
    reviewed = _filter_claims(result, verdicts)
    assert isinstance(reviewed, GroupAnalysis)
    assert len(reviewed.dynamics) == 1
    assert reviewed.dynamics[0].qa_verdict == "WEAK_EVIDENCE"
    assert reviewed.dynamics[0].qa_reason == "one example"


def test_qa_does_not_save_unsupported_required_pair_claims() -> None:
    claim = _claim(title="Pair dynamic")
    result = PairAnalysis(
        dynamic=claim,
        similarities=[],
        differences=[],
        collaboration=_claim(title="Collaboration"),
    )
    verdicts = {
        "g0": ClaimVerdict(id="g0", verdict="UNSUPPORTED", reason="no evidence"),
        "g1": ClaimVerdict(id="g1", verdict="VALID", reason="supported"),
    }
    with pytest.raises(JobError, match="insufficient_evidence"):
        _filter_claims(result, verdicts)
