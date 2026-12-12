"""Group and pair jobs through the API using the labelled test-only fake provider."""

from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.ai.types import StructuredRequest
from app.main import create_app
from app.pipeline.group_schema import ClaimQA, GroupAnalysis, PairAnalysis
from tests.doubles.fake_provider import FakeProvider
from tests.integration.test_analysis_api import answer as map_answer
from tests.integration.test_analysis_api import wait_for_job
from tests.integration.test_chats_api import upload


def claim(title: str, message_id: str = "m1") -> dict[str, Any]:
    return {
        "title": title,
        "text": "The participants exchange messages about the same plan.",
        "message_ids": [message_id],
        "participant_ids": ["p1", "p2"],
    }


def provider_answer(request: StructuredRequest[Any]) -> BaseModel:
    if request.task == "conversation_intelligence_part":
        return map_answer(request)
    if request.task == "group_analysis":
        return GroupAnalysis.model_validate(
            {
                "archetype": "The shared planning room",
                "overview": claim("Group portrait", "m1"),
                "dynamics": [claim("Planning rhythm", "m1"), claim("Unsupported claim", "m2")],
                "collective_humour": [],
                "roles": [claim("Conversational contributions", "m3")],
                "awards": [claim("Reliable planner award", "m4")],
                "uncertainties": [],
            }
        )
    if request.task == "pair_analysis":
        block = request.user.split("<chat_data>")[-1].split("</chat_data>")[0]
        message_ids = [
            row["id"]
            for line in block.splitlines()
            if line.startswith("{")
            if (row := json.loads(line)).get("p") in {"p1", "p2"}
        ]
        return PairAnalysis.model_validate(
            {
                "dynamic": claim("Pair rhythm", message_ids[0]),
                "similarities": [claim("Shared planning style", message_ids[1])],
                "differences": [],
                "collaboration": claim("How they work together", message_ids[2]),
            }
        )
    if request.task == "group_claim_qa":
        text = request.user.split("Claims: ", 1)[1].split("\nReferenced chat messages:", 1)[0]
        items = json.loads(text)
        verdicts = [
            {
                "id": item["id"],
                "verdict": "UNSUPPORTED" if item["title"] == "Unsupported claim" else "VALID",
                "reason": "No cited message supports this claim."
                if item["title"] == "Unsupported claim"
                else "The cited message supports this claim.",
            }
            for item in items
        ]
        return ClaimQA.model_validate({"verdicts": verdicts})
    raise AssertionError(f"Unexpected fake-provider task: {request.task}")


@pytest.fixture
def client(make_settings) -> Iterator[TestClient]:  # type: ignore[no-untyped-def]
    provider = FakeProvider(provider_answer)
    with TestClient(create_app(make_settings(), ai_provider=provider)) as test_client:
        yield test_client


def test_group_and_pair_jobs_review_claims_and_return_evidence(client: TestClient) -> None:
    uploaded = upload(client)
    assert uploaded.status_code == 201, uploaded.text
    chat_id = uploaded.json()["id"]
    started_map = client.post(f"/api/chats/{chat_id}/intelligence", json={"consent": True})
    assert started_map.status_code == 202
    assert wait_for_job(client, started_map.json()["job"]["id"])["status"] == "succeeded"

    started_group = client.post(f"/api/chats/{chat_id}/group")
    assert started_group.status_code == 202
    assert wait_for_job(client, started_group.json()["job"]["id"])["status"] == "succeeded"
    group = client.get(f"/api/chats/{chat_id}/group").json()["result"]
    assert group["data"]["overview"]["qa_verdict"] == "VALID"
    assert [item["title"] for item in group["data"]["dynamics"]] == ["Planning rhythm"]
    assert group["data"]["dynamics"][0]["message_ids"][0] in group["evidence"]

    started_pair = client.post(
        f"/api/chats/{chat_id}/pairs", json={"participant_a": "p1", "participant_b": "p2"}
    )
    assert started_pair.status_code == 202
    assert wait_for_job(client, started_pair.json()["job"]["id"])["status"] == "succeeded"
    pair = client.get(
        f"/api/chats/{chat_id}/pairs", params={"participant_a": "p1", "participant_b": "p2"}
    ).json()["result"]
    assert pair["data"]["dynamic"]["qa_verdict"] == "VALID"
    assert pair["data"]["collaboration"]["message_ids"][0] in pair["evidence"]


def test_group_analysis_obeys_consent_and_map_gates(client: TestClient) -> None:
    uploaded = upload(client)
    assert uploaded.status_code == 201, uploaded.text
    chat_id = uploaded.json()["id"]
    assert client.post(f"/api/chats/{chat_id}/group").status_code == 400
    consented_map = client.post(f"/api/chats/{chat_id}/intelligence", json={"consent": True})
    assert consented_map.status_code == 202
    assert wait_for_job(client, consented_map.json()["job"]["id"])["status"] == "succeeded"
    assert client.post(f"/api/chats/{chat_id}/group").status_code == 202
