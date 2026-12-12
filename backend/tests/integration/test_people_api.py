"""People tab and profiles end to end through the API, with a labelled fake provider."""

from __future__ import annotations

import asyncio
import json
import re
from collections.abc import Callable, Iterator
from datetime import datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel
from sqlalchemy import func, select

from app.ai.errors import AIError, AIErrorCategory
from app.ai.types import StructuredRequest
from app.db.models import Artifact
from app.main import create_app
from app.pipeline.profile_schema import (
    BehaviourExtraction,
    CharacterMatches,
    PersonalityProfile,
    QAReport,
    RoastSet,
)
from tests.doubles.fake_provider import FakeProvider
from tests.integration.test_analysis_api import answer as map_answer
from tests.integration.test_analysis_api import wait_for_job
from tests.integration.test_chats_api import upload

PEOPLE = ["Asha", "Ravi", "Meena"]


def group_chat() -> bytes:
    """Asha and Ravi write 20 messages each over several days; Meena only 3."""
    start = datetime(2025, 2, 1, 18)
    lines = []
    for i in range(43):
        who = "Meena" if i >= 40 else PEOPLE[i % 2]
        t = start + timedelta(hours=9 * i)
        lines.append(f"{t:%d/%m/%Y, %H:%M} - {who}: message {i} about chai and the weekend")
    return ("\n".join(lines) + "\n").encode()


def chat_lines(request: StructuredRequest[Any]) -> list[dict[str, Any]]:
    block = request.user.split("<chat_data>")[-1].split("</chat_data>")[0]
    return [json.loads(line) for line in block.splitlines() if line.startswith("{")]


def block(request: StructuredRequest[Any], tag: str) -> Any:
    return json.loads(request.user.split(f"<{tag}>")[1].split(f"</{tag}>")[0])


def subject(request: StructuredRequest[Any]) -> str:
    found = re.search(r"participant id (p\d+)", request.user)
    assert found
    return found.group(1)


class Script:
    """The fake model's behaviour per task; tests override single steps."""

    def __init__(self) -> None:
        self.personality_text = "Sends {{messages}} messages and plans every outing."
        # Per participant id; the default archetype and picks are used for everyone else.
        self.archetypes: dict[str, str] = {}
        self.picks: dict[str, dict[str, str]] = {}
        self.roasts = [
            "Plans the weekend like a wedding coordinator with a deadline.",
            "Treats chai as a scheduled meeting.",
            "Replies with the urgency of a sleepy tortoise.",
        ]
        self.roast_verdicts = {"r3": "INAPPROPRIATE"}
        self.obs_verdicts = {"o3": "UNSUPPORTED"}

    def __call__(self, request: StructuredRequest[Any]) -> BaseModel:
        handler: Callable[[StructuredRequest[Any]], BaseModel] = getattr(self, request.task)
        return handler(request)

    def conversation_intelligence_part(self, request: StructuredRequest[Any]) -> BaseModel:
        return map_answer(request)

    def behaviour_part(self, request: StructuredRequest[Any]) -> BaseModel:
        pid = subject(request)
        own = [line["id"] for line in chat_lines(request) if line.get("p") == pid]
        observations = [
            {
                "id": f"o{n}",
                "category": "conversation_habits",
                "title": f"Habit {n}",
                "observation": "Brings up chai plans.",
                "explanation": "Keeps the weekend moving.",
                "context": "Evenings.",
                "frequency": "recurring",
                "message_ids": [own[n], own[n + 5]],
                "evidence_strength": "moderate",
                "confidence": "medium",
                "alternative_interpretation": "Might just like chai.",
            }
            for n in (1, 2, 3)
        ]
        return BehaviourExtraction.model_validate(
            {"observations": observations, "uncertainties": []}
        )

    def _verdicts(self, request: StructuredRequest[Any], verdicts: dict[str, str]) -> QAReport:
        items = block(request, "items")
        return QAReport.model_validate(
            {
                "verdicts": [
                    {"id": i["id"], "verdict": verdicts.get(i["id"], "VALID"), "reason": "ok"}
                    for i in items
                ]
            }
        )

    def qa_observations(self, request: StructuredRequest[Any]) -> BaseModel:
        return self._verdicts(request, self.obs_verdicts)

    def qa_roasts(self, request: StructuredRequest[Any]) -> BaseModel:
        return self._verdicts(request, self.roast_verdicts)

    def personality(self, request: StructuredRequest[Any]) -> BaseModel:
        claim = {"text": self.personality_text, "observation_ids": ["o1"]}
        return PersonalityProfile.model_validate(
            {
                "archetype": self.archetypes.get(subject(request), "The Chai Scheduler"),
                "signature_sentence": "If there is a plan, they made it.",
                "narrative": [self.personality_text],
                "narrative_observation_ids": ["o1", "o2"],
                "signature_traits": [
                    {"name": "Planner", "explanation": "Sets times.", "observation_ids": ["o1"]}
                ],
                "humour_profile": claim,
                "group_role": claim,
                "contradictions": [],
                "changes_over_time": None,
            }
        )

    def character_match(self, request: StructuredRequest[Any]) -> BaseModel:
        claim = {"text": "Both organise everyone.", "observation_ids": ["o1"]}
        picks = self.picks.get(subject(request)) or {
            "best": "leslie_knope",
            "second": "monica_geller",
            "funniest": "dwight_schrute",
            "villain": "loki",
            "contrast": "ron_swanson",
        }
        return CharacterMatches.model_validate(
            {
                "matches": [
                    {
                        "slot": slot,
                        "character_id": cid,
                        "fit": "opposite" if slot == "contrast" else "strong",
                        "headline": "Organised energy",
                        "similarities": [claim],
                        "differences": [claim],
                    }
                    for slot, cid in picks.items()
                ]
            }
        )

    def roasts_step(self, request: StructuredRequest[Any]) -> BaseModel:
        return RoastSet.model_validate(
            {
                "roasts": [
                    {"id": f"r{i + 1}", "category": "humour", "text": t, "observation_ids": ["o1"]}
                    for i, t in enumerate(self.roasts)
                ]
            }
        )


def make(make_settings: Any, script: Script) -> tuple[Iterator[TestClient], FakeProvider]:  # type: ignore[no-untyped-def]
    provider = FakeProvider(lambda r: script.roasts_step(r) if r.task == "roasts" else script(r))
    app = create_app(make_settings(), ai_provider=provider)

    def clients() -> Iterator[TestClient]:
        with TestClient(app) as client:
            yield client

    return clients(), provider


@pytest.fixture
def script() -> Script:
    return Script()


@pytest.fixture
def setup(make_settings, script) -> Iterator[tuple[TestClient, FakeProvider, str]]:  # type: ignore[no-untyped-def]
    clients, provider = make(make_settings, script)
    for client in clients:
        chat_id = upload(client, data=group_chat(), filename="group.txt").json()["id"]
        yield client, provider, chat_id


def build_map(client: TestClient, chat_id: str) -> None:
    started = client.post(f"/api/chats/{chat_id}/intelligence", json={"consent": True}).json()
    assert wait_for_job(client, started["job"]["id"])["status"] == "succeeded"


def run_profile(
    client: TestClient, chat_id: str, pid: str = "p1", config: dict[str, str] | None = None
) -> dict[str, Any]:
    response = client.post(
        f"/api/chats/{chat_id}/people/{pid}/profile", json={"config": config or {}}
    )
    assert response.status_code == 202, response.text
    return wait_for_job(client, response.json()["job"]["id"])


def count(client: TestClient, kind: str) -> int:
    with client.app.state.db.session_factory() as db:  # type: ignore[attr-defined]
        return int(
            db.scalar(select(func.count()).select_from(Artifact).where(Artifact.kind == kind)) or 0
        )


# --- tests ------------------------------------------------------------------------------------


def test_people_lists_eligibility_and_requires_the_map(setup) -> None:  # type: ignore[no-untyped-def]
    client, _, chat_id = setup
    people = client.get(f"/api/chats/{chat_id}/people").json()
    assert people["map_ready"] is False and people["min_text_messages"] == 15
    eligible = {p["display_name"]: p["eligible"] for p in people["people"]}
    assert eligible == {"Asha": True, "Ravi": True, "Meena": False}

    no_consent = client.post(f"/api/chats/{chat_id}/people/p1/profile", json={})
    assert no_consent.json()["error"]["category"] == "consent_required"
    # With consent recorded but no map built, a profile is refused. (Consent is set directly:
    # requesting the map would queue a job the background runner can finish first.)
    with client.app.state.db.session_factory() as db:  # type: ignore[attr-defined]
        from app.db.models import Chat

        chat = db.get(Chat, chat_id)
        assert chat is not None
        chat.ai_consent_at = datetime.now()
        db.commit()
    no_map = client.post(f"/api/chats/{chat_id}/people/p1/profile", json={})
    assert no_map.status_code == 409 and no_map.json()["error"]["category"] == "map_required"


def test_full_profile_with_evidence_qa_and_python_numbers(setup) -> None:  # type: ignore[no-untyped-def]
    client, provider, chat_id = setup
    build_map(client, chat_id)
    job = run_profile(client, chat_id)
    assert job["status"] == "succeeded", job
    tasks = provider.tasks()[1:]
    # Observations, their check and the profile run in order; matches and roasts then run
    # concurrently, so only the roasts' own check is ordered after them.
    assert tasks[:3] == ["behaviour_part", "qa_observations", "personality"]
    assert sorted(tasks[3:]) == ["character_match", "qa_roasts", "roasts"]
    assert tasks.index("qa_roasts") > tasks.index("roasts")
    state = client.get(f"/api/chats/{chat_id}/people/p1").json()
    assert state["status"] == "ready"
    # QA dropped the unsupported observation; evidence is the real stored messages.
    assert [o["id"] for o in state["observations"]] == ["o1", "o2"]
    assert state["observations_dropped"] == {"UNSUPPORTED": 1}
    cited = {m for o in state["observations"] for m in o["message_ids"]}
    assert set(state["evidence"]) == cited
    assert all(state["evidence"][m]["participant_id"] == "p1" for m in cited)
    assert all("chai" in state["evidence"][m]["text"] for m in cited)
    # The number in the profile is the measured one, filled in by Python.
    assert state["measured"]["messages"] == 20
    assert state["profile"]["narrative"][0] == "Sends 20 messages and plans every outing."
    with client.app.state.db.session_factory() as db:  # type: ignore[attr-defined]
        stored = db.scalar(select(Artifact).where(Artifact.kind == "personality_profile"))
        assert stored is not None
        # Saved with the placeholder; filled from current statistics on every read.
        assert stored.data["profile"]["narrative"][0].startswith("Sends {{messages}}")
    # Catalogue characters are attached; the inappropriate roast was removed.
    assert [m["slot"] for m in state["matches"]][:1] == ["best"]
    assert state["matches"][0]["character"]["name"] == "Leslie Knope"
    assert [r["id"] for r in state["roasts"]["items"]] == ["r1", "r2"]
    assert state["roasts"]["dropped"] == {"INAPPROPRIATE": 1}
    people = client.get(f"/api/chats/{chat_id}/people").json()["people"]
    assert next(p for p in people if p["id"] == "p1")["status"] == "ready"


def test_roast_level_change_and_regeneration_rerun_only_roasts(setup) -> None:  # type: ignore[no-untyped-def]
    client, provider, chat_id = setup
    build_map(client, chat_id)
    assert run_profile(client, chat_id)["status"] == "succeeded"
    before = len(provider.requests)

    light = client.get(f"/api/chats/{chat_id}/people/p1", params={"roast": "light"}).json()
    assert light["profile"] is not None and light["roasts"] is None
    assert light["status"] == "not_started"
    assert run_profile(client, chat_id, config={"roast": "light"})["status"] == "succeeded"
    assert provider.tasks()[before:] == ["roasts", "qa_roasts"]

    before = len(provider.requests)
    response = client.post(f"/api/chats/{chat_id}/people/p1/roasts", json={"config": {}})
    assert response.status_code == 202
    assert wait_for_job(client, response.json()["job"]["id"])["status"] == "succeeded"
    assert provider.tasks()[before:] == ["roasts", "qa_roasts"]
    assert "seed: 1" in provider.requests[before].user
    state = client.get(f"/api/chats/{chat_id}/people/p1").json()
    assert state["roasts"]["variant"] == 1
    assert count(client, "personality_profile") == 1 and count(client, "observations") == 1

    # Everything cached: asking again creates no job and calls nothing.
    again = client.post(f"/api/chats/{chat_id}/people/p1/profile", json={})
    assert again.status_code == 200 and again.json()["status"] == "ready"


def test_too_few_messages_is_refused_honestly(setup) -> None:  # type: ignore[no-untyped-def]
    client, _, chat_id = setup
    build_map(client, chat_id)
    meena = client.get(f"/api/chats/{chat_id}/people/p3").json()
    assert meena["eligible"] is False and "fewer than 15" in meena["unavailable_reason"]
    refused = client.post(f"/api/chats/{chat_id}/people/p3/profile", json={})
    assert refused.status_code == 422
    assert refused.json()["error"]["category"] == "insufficient_data"
    assert client.get(f"/api/chats/{chat_id}/people/p9").status_code == 404


def test_model_numbers_fail_the_step_and_retry_reuses_observations(setup, script) -> None:  # type: ignore[no-untyped-def]
    client, provider, chat_id = setup
    build_map(client, chat_id)
    script.personality_text = "Sent 412 messages."  # a number the model made up
    failed = run_profile(client, chat_id)
    assert failed["status"] == "failed" and failed["error_category"] == "invalid_output"
    assert count(client, "personality_profile") == 0
    assert count(client, "observations") == 1  # verified observations were kept

    script.personality_text = "Sends {{messages}} messages."
    before = len(provider.requests)
    assert run_profile(client, chat_id)["status"] == "succeeded"
    assert provider.tasks()[before] == "personality"  # no second extraction or QA


def test_roasts_on_forbidden_subjects_are_rejected(setup, script) -> None:  # type: ignore[no-untyped-def]
    client, _, chat_id = setup
    build_map(client, chat_id)
    script.roasts = ["Roasting their weight."]
    failed = run_profile(client, chat_id)
    assert failed["status"] == "failed" and failed["error_category"] == "invalid_output"
    assert count(client, "roasts") == 0


def test_profiles_are_private_to_the_owner(setup, make_settings) -> None:  # type: ignore[no-untyped-def]
    client, _, chat_id = setup
    other = TestClient(client.app)
    assert other.get(f"/api/chats/{chat_id}/people").status_code == 404
    assert other.post(f"/api/chats/{chat_id}/people/p1/profile", json={}).status_code == 404


class _SlowProvider(FakeProvider):
    """TEST DOUBLE: delays the matches and roasts calls and records how many overlap."""

    def __init__(self, responder: Any) -> None:
        super().__init__(responder)
        self.in_flight = 0
        self.max_in_flight = 0

    async def generate_structured(self, request: StructuredRequest[Any]) -> Any:  # type: ignore[override]
        if request.task not in ("character_match", "roasts"):
            return await super().generate_structured(request)
        self.in_flight += 1
        self.max_in_flight = max(self.max_in_flight, self.in_flight)
        try:
            await asyncio.sleep(0.2)
            return await super().generate_structured(request)
        finally:
            self.in_flight -= 1


def test_matches_and_roasts_run_concurrently(make_settings, script) -> None:  # type: ignore[no-untyped-def]
    provider = _SlowProvider(lambda r: script.roasts_step(r) if r.task == "roasts" else script(r))
    with TestClient(create_app(make_settings(), ai_provider=provider)) as client:
        chat_id = upload(client, data=group_chat(), filename="group.txt").json()["id"]
        build_map(client, chat_id)
        assert run_profile(client, chat_id)["status"] == "succeeded"
        state = client.get(f"/api/chats/{chat_id}/people/p1").json()
    assert provider.max_in_flight == 2
    assert state["matches"] and state["roasts"]["items"]


def test_a_failing_parallel_step_fails_the_job_with_its_own_category(make_settings, script) -> None:  # type: ignore[no-untyped-def]
    def answer(request: StructuredRequest[Any]) -> Any:
        if request.task == "character_match":
            return AIError(AIErrorCategory.QUOTA_EXHAUSTED)
        return script.roasts_step(request) if request.task == "roasts" else script(request)

    with TestClient(create_app(make_settings(), ai_provider=FakeProvider(answer))) as client:
        chat_id = upload(client, data=group_chat(), filename="group.txt").json()["id"]
        build_map(client, chat_id)
        job = run_profile(client, chat_id)
    assert job["status"] == "failed"
    assert job["error_category"] == "quota_exhausted"


def three_people_chat() -> bytes:
    """Asha, Ravi and Kabir write 20 messages each."""
    start = datetime(2025, 2, 1, 18)
    lines = [
        f"{start + timedelta(hours=9 * i):%d/%m/%Y, %H:%M} - {['Asha', 'Ravi', 'Kabir'][i % 3]}: "
        f"message {i} about chai and the weekend"
        for i in range(60)
    ]
    return ("\n".join(lines) + "\n").encode()


def latest(provider: FakeProvider, task: str, pid: str) -> StructuredRequest[Any]:
    return [r for r in provider.requests if r.task == task and subject(r) == pid][-1]


def test_an_archetype_word_or_character_goes_to_at_most_two_people(make_settings, script) -> None:  # type: ignore[no-untyped-def]
    clients, provider = make(make_settings, script)
    for client in clients:
        chat_id = upload(client, data=three_people_chat(), filename="g.txt").json()["id"]
        build_map(client, chat_id)
        # Two people may share "The Chai Scheduler" and the same characters...
        assert run_profile(client, chat_id, "p1")["status"] == "succeeded"
        assert run_profile(client, chat_id, "p2")["status"] == "succeeded"
        assert block(latest(provider, "personality", "p2"), "used_words") == []

        # ...a third may not: the used words are named in the prompt and enforced.
        job = run_profile(client, chat_id, "p3")
        assert job["status"] == "failed" and job["error_category"] == "invalid_output"
        assert block(latest(provider, "personality", "p3"), "used_words") == ["chai", "scheduler"]

        # With a fresh archetype the profile passes, but the same five characters don't:
        # they are no longer offered in the catalogue.
        script.archetypes["p3"] = "The Weekend Archivist"
        job = run_profile(client, chat_id, "p3")
        assert job["status"] == "failed" and job["error_category"] == "invalid_output"
        offered = {c["id"] for c in block(latest(provider, "character_match", "p3"), "catalogue")}
        assert offered.isdisjoint(
            {"leslie_knope", "monica_geller", "dwight_schrute", "loki", "ron_swanson"}
        )
        assert any(
            c["villain"] for c in block(latest(provider, "character_match", "p3"), "catalogue")
        )

        script.picks["p3"] = {
            "best": "hermione_granger",
            "second": "amy_santiago",
            "funniest": "andy_dwyer",
            "villain": "light_yagami",
            "contrast": "rosa_diaz",
        }
        assert run_profile(client, chat_id, "p3")["status"] == "succeeded"
        state = client.get(f"/api/chats/{chat_id}/people/p3").json()
        assert state["profile"]["archetype"] == "The Weekend Archivist"
        assert state["matches"][0]["character"]["name"] == "Hermione Granger"
