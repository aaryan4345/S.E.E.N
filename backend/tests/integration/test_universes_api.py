from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.ai.types import StructuredRequest
from app.main import create_app
from app.pipeline.universe_schema import UniverseClaimQA, UniverseDraft
from tests.doubles.fake_provider import FakeProvider
from tests.integration.test_analysis_api import wait_for_job
from tests.integration.test_chats_api import upload
from tests.integration.test_groups_api import provider_answer as shared_provider_answer


def provider_answer(request: StructuredRequest[Any]) -> BaseModel:
    if request.task not in {"universe_creation", "universe_claim_qa"}:
        return shared_provider_answer(request)
    if request.task == "universe_creation":
        return UniverseDraft.model_validate(
            {
                "series_title": "The Saturday Protocol",
                "tagline": "One plan, three competing versions.",
                "genre": "Original ensemble adventure",
                "group_identity": "A crew whose plans grow more elaborate by the message.",
                "cast": [
                    {
                        "participant_id": pid,
                        "role": role,
                        "archetype": archetype,
                        "superpower": "Turning a suggestion into a workable plan",
                        "fictional_weakness": "Over-preparing the getaway snacks",
                        "character_arc": "Learns when the plan is ready to leave the page.",
                        "signature_move": "The last-minute checklist",
                        "catchphrase": "What time are we actually leaving?",
                        "explanation": "Their messages add concrete details to the group plan.",
                        "message_ids": [mid],
                    }
                    for pid, role, archetype, mid in [
                        ("p1", "Strategist", "The Planner", "m3"),
                        ("p2", "Wildcard", "The Timing Negotiator", "m4"),
                        ("p3", "Support lead", "The Quiet Anchor", "m7"),
                    ]
                ],
                "setting": "A fictional city where every outing begins with a group poll.",
                "main_conflict": "The crew must agree on one departure time.",
                "season_arc": "Each episode tests a different part of their plan.",
                "episodes": [
                    {"title": f"Episode {i}", "description": "A fictional planning mishap."}
                    for i in range(1, 4)
                ],
                "finale": "The crew finally starts the trip together.",
                "post_credit_scene": "A new plan appears on the board.",
                "compatibility": [
                    {
                        "kind": kind,
                        "title": kind.replace("_", " ").title(),
                        "participant_ids": ["p1", "p2"],
                        "explanation": "Their messages show complementary planning styles.",
                        "message_ids": ["m3", "m4"],
                    }
                    for kind in [
                        "best_duo",
                        "funniest_duo",
                        "rival_duo",
                        "best_team",
                        "unlikely_alliance",
                    ]
                ],
            }
        )
    items = json.loads(request.user.split("Claims: ", 1)[1].splitlines()[0])
    return UniverseClaimQA.model_validate(
        {
            "verdicts": [
                {"id": item["id"], "verdict": "VALID", "reason": "Supported by cited messages."}
                for item in items
            ]
        }
    )


@pytest.fixture
def universe_client(make_settings) -> Iterator[tuple[TestClient, FakeProvider]]:  # type: ignore[no-untyped-def]
    provider = FakeProvider(provider_answer)
    with TestClient(create_app(make_settings(), ai_provider=provider)) as client:
        yield client, provider


def test_universe_creation_is_comparative_evidence_checked_and_cached(universe_client) -> None:  # type: ignore[no-untyped-def]
    client, provider = universe_client
    chat_id = upload(client).json()["id"]
    map_job = client.post(f"/api/chats/{chat_id}/intelligence", json={"consent": True}).json()[
        "job"
    ]
    assert wait_for_job(client, map_job["id"])["status"] == "succeeded"
    group_job = client.post(f"/api/chats/{chat_id}/group").json()["job"]
    assert wait_for_job(client, group_job["id"])["status"] == "succeeded"

    config = {"kind": "anime", "tone": "balanced", "custom_name": ""}
    started = client.post(f"/api/chats/{chat_id}/universe", json={"config": config})
    assert started.status_code == 202, started.text
    assert wait_for_job(client, started.json()["job"]["id"])["status"] == "succeeded"
    result = client.get(f"/api/chats/{chat_id}/universe", params={"kind": "anime"}).json()
    assert result["status"] == "ready"
    assert result["result"]["data"]["series_title"] == "The Saturday Protocol"
    assert {item["participant_id"] for item in result["result"]["data"]["cast"]} == {
        "p1",
        "p2",
        "p3",
    }
    assert len(result["result"]["data"]["episodes"]) == 3
    assert len(result["result"]["data"]["compatibility"]) == 5
    for character in result["result"]["data"]["cast"]:
        assert character["qa_verdict"] == "VALID"
        assert set(character["message_ids"]).issubset(result["result"]["evidence"])
    assert provider.tasks().count("universe_creation") == 1
    assert provider.tasks().count("universe_claim_qa") == 1

    again = client.post(f"/api/chats/{chat_id}/universe", json={"config": config})
    assert again.status_code == 200
    assert provider.tasks().count("universe_creation") == 1
    custom = client.post(
        f"/api/chats/{chat_id}/universe",
        json={"config": {"kind": "custom", "tone": "comedy", "custom_name": "Space station"}},
    )
    assert custom.status_code == 202
    assert wait_for_job(client, custom.json()["job"]["id"])["status"] == "succeeded"
    assert provider.tasks().count("universe_creation") == 2
    assert provider.tasks().count("conversation_intelligence_part") == 1
    custom_result = client.get(
        f"/api/chats/{chat_id}/universe",
        params={"kind": "custom", "tone": "comedy", "custom_name": "Space station"},
    ).json()
    assert custom_result["status"] == "ready"


def test_universe_requires_existing_map_and_group_portrait(universe_client) -> None:  # type: ignore[no-untyped-def]
    client, _ = universe_client
    chat_id = upload(client).json()["id"]
    body = {"config": {"kind": "sitcom", "tone": "comedy", "custom_name": ""}}
    assert client.post(f"/api/chats/{chat_id}/universe", json=body).status_code == 400
    map_job = client.post(f"/api/chats/{chat_id}/intelligence", json={"consent": True}).json()[
        "job"
    ]
    assert wait_for_job(client, map_job["id"])["status"] == "succeeded"
    assert client.post(f"/api/chats/{chat_id}/universe", json=body).status_code == 409


def test_universe_rejects_custom_without_name(universe_client) -> None:  # type: ignore[no-untyped-def]
    client, _ = universe_client
    chat_id = upload(client).json()["id"]
    response = client.post(
        f"/api/chats/{chat_id}/universe",
        json={"config": {"kind": "custom", "tone": "comedy", "custom_name": ""}},
    )
    assert response.status_code == 422


def test_visual_assets_are_generated_on_demand_private_and_deleted_with_chat(
    universe_client,
) -> None:  # type: ignore[no-untyped-def]
    client, provider = universe_client
    chat_id = upload(client).json()["id"]
    map_job = client.post(f"/api/chats/{chat_id}/intelligence", json={"consent": True}).json()[
        "job"
    ]
    assert wait_for_job(client, map_job["id"])["status"] == "succeeded"
    group_job = client.post(f"/api/chats/{chat_id}/group").json()["job"]
    assert wait_for_job(client, group_job["id"])["status"] == "succeeded"
    config = {"kind": "anime", "tone": "balanced", "custom_name": ""}
    universe_job = client.post(f"/api/chats/{chat_id}/universe", json={"config": config}).json()[
        "job"
    ]
    assert wait_for_job(client, universe_job["id"])["status"] == "succeeded"

    queued = client.post(
        f"/api/chats/{chat_id}/visuals", json={"config": config, "subject": "poster"}
    )
    assert queued.status_code == 202
    assert wait_for_job(client, queued.json()["job"]["id"])["status"] == "succeeded"
    ready = client.get(f"/api/chats/{chat_id}/visuals", params={"subject": "poster"}).json()
    assert ready["status"] == "ready"
    image = client.get(ready["asset"]["url"])
    assert image.status_code == 200
    assert image.headers["content-type"] == "image/png"
    assert image.headers["cache-control"] == "private, no-store"
    assert image.content.startswith(b"\x89PNG\r\n\x1a\n")
    prompt = provider.image_prompts[0]
    assert "Riya Kapoor" not in prompt and "Sam Wilson" not in prompt
    assert "What time are we actually leaving?" not in prompt
    assert "Do not infer anyone's real appearance" in prompt or "real person's face" in prompt

    with client.app.state.db.session_factory() as db:  # type: ignore[attr-defined]
        from app.db.models import ImageAsset

        asset = db.query(ImageAsset).one()
        image_path = client.app.state.settings.data_dir / "images" / chat_id / asset.storage_key  # type: ignore[attr-defined]
        assert image_path.is_file()
    assert client.delete(f"/api/chats/{chat_id}").status_code == 204
    assert not image_path.exists()


def test_unsupported_compatibility_is_omitted_not_fatal(make_settings) -> None:  # type: ignore[no-untyped-def]
    """A chat with no evidence of a rivalry gets no rival duo; the rest of the universe stays."""

    def rejecting_rival(request: StructuredRequest[Any]) -> Any:
        answer = provider_answer(request)
        if request.task != "universe_claim_qa":
            return answer
        items = json.loads(request.user.split("Claims: ", 1)[1].splitlines()[0])
        rival = {item["id"] for item in items if "rival" in json.dumps(item).lower()}
        assert rival, "the QA request should include the rival duo claim"
        for verdict in answer.verdicts:
            if verdict.id in rival:
                verdict.verdict = "UNSUPPORTED"
                verdict.reason = "No cited message shows any rivalry."
        return answer

    with TestClient(
        create_app(make_settings(), ai_provider=FakeProvider(rejecting_rival))
    ) as client:
        chat_id = upload(client).json()["id"]
        map_job = client.post(f"/api/chats/{chat_id}/intelligence", json={"consent": True})
        assert wait_for_job(client, map_job.json()["job"]["id"])["status"] == "succeeded"
        group_job = client.post(f"/api/chats/{chat_id}/group").json()["job"]
        assert wait_for_job(client, group_job["id"])["status"] == "succeeded"
        started = client.post(
            f"/api/chats/{chat_id}/universe",
            json={"config": {"kind": "anime", "tone": "balanced", "custom_name": ""}},
        )
        assert wait_for_job(client, started.json()["job"]["id"])["status"] == "succeeded"
        data = client.get(f"/api/chats/{chat_id}/universe", params={"kind": "anime"}).json()
        kinds = [item["kind"] for item in data["result"]["data"]["compatibility"]]
        assert "rival_duo" not in kinds
        assert len(kinds) == 4
        assert len(data["result"]["data"]["cast"]) == 3
