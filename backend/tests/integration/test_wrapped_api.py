"""Wrapped values remain deterministic, and Lore citations resolve to stored messages."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.ai.types import StructuredRequest
from app.main import create_app
from app.pipeline.wrapped import validate_narrative
from app.pipeline.wrapped_schema import WrappedNarrative
from tests.doubles.fake_provider import FakeProvider
from tests.integration.test_analysis_api import answer as map_answer
from tests.integration.test_analysis_api import wait_for_job
from tests.integration.test_chats_api import upload


def test_narrative_cannot_add_numeric_claims() -> None:
    narrative = WrappedNarrative(
        headline="One busy year",
        year_summary="A year of showing up.",
        highlight="The group kept its plans moving.",
    )
    assert validate_narrative(narrative)


def response(request: StructuredRequest[Any]) -> BaseModel:
    if request.task == "conversation_intelligence_part":
        return map_answer(request)
    if request.task == "wrapped_narrative":
        assert '"signature_phrases":' in request.user
        return WrappedNarrative(
            headline="A busy year",
            year_summary="A year of showing up.",
            highlight="The group kept its plans moving.",
        )
    raise AssertionError(f"Unexpected task {request.task}")


def test_wrapped_numbers_and_lore_evidence_are_server_grounded(make_settings) -> None:  # type: ignore[no-untyped-def]
    provider = FakeProvider(response)
    with TestClient(create_app(make_settings(), ai_provider=provider)) as client:
        chat_id = upload(client).json()["id"]
        started_map = client.post(f"/api/chats/{chat_id}/intelligence", json={"consent": True})
        assert started_map.status_code == 202
        assert wait_for_job(client, started_map.json()["job"]["id"])["status"] == "succeeded"

        started = client.post(f"/api/chats/{chat_id}/wrapped", json={"year": 2024})
        assert started.status_code == 202
        assert wait_for_job(client, started.json()["job"]["id"])["status"] == "succeeded"
        recap = client.get(f"/api/chats/{chat_id}/wrapped", params={"year": 2024}).json()
        assert recap["status"] == "ready"
        assert recap["facts"]["messages"] == 6
        assert recap["narrative"]["headline"] == "A busy year"

        lore = client.get(f"/api/chats/{chat_id}/lore").json()
        assert lore["status"] == "ready"
        assert lore["overview"]
        assert all(
            mid in lore["evidence"] for joke in lore["running_jokes"] for mid in joke["message_ids"]
        )

        person = client.post(
            f"/api/chats/{chat_id}/wrapped", json={"year": 2024, "participant_id": "p1"}
        )
        assert person.status_code == 202
        assert wait_for_job(client, person.json()["job"]["id"])["status"] == "succeeded"
        individual = client.get(
            f"/api/chats/{chat_id}/wrapped", params={"year": 2024, "participant_id": "p1"}
        ).json()
        assert individual["facts"]["messages"] == 2

        empty_year = client.post(f"/api/chats/{chat_id}/wrapped", json={"year": 2025})
        assert empty_year.status_code == 202
        empty_job = wait_for_job(client, empty_year.json()["job"]["id"])
        assert empty_job["status"] == "failed"
        assert empty_job["error_category"] == "no_data"


def test_wrapped_regenerate_replaces_cached_recap(make_settings) -> None:  # type: ignore[no-untyped-def]
    headlines = iter(["A busy year", "A steady year"])

    def changing(request: StructuredRequest[Any]) -> BaseModel:
        if request.task == "wrapped_narrative":
            return WrappedNarrative(
                headline=next(headlines),
                year_summary="A year of showing up.",
                highlight="The group kept its plans moving.",
            )
        return response(request)

    provider = FakeProvider(changing)
    with TestClient(create_app(make_settings(), ai_provider=provider)) as client:
        chat_id = upload(client).json()["id"]
        started_map = client.post(f"/api/chats/{chat_id}/intelligence", json={"consent": True})
        assert wait_for_job(client, started_map.json()["job"]["id"])["status"] == "succeeded"
        first = client.post(f"/api/chats/{chat_id}/wrapped", json={"year": 2024})
        assert wait_for_job(client, first.json()["job"]["id"])["status"] == "succeeded"

        cached = client.post(f"/api/chats/{chat_id}/wrapped", json={"year": 2024})
        assert cached.status_code == 200
        assert cached.json()["narrative"]["headline"] == "A busy year"

        again = client.post(
            f"/api/chats/{chat_id}/wrapped", json={"year": 2024, "regenerate": True}
        )
        assert again.status_code == 202
        assert again.json()["status"] in ("queued", "running")
        assert wait_for_job(client, again.json()["job"]["id"])["status"] == "succeeded"
        recap = client.get(f"/api/chats/{chat_id}/wrapped", params={"year": 2024}).json()
        assert recap["status"] == "ready"
        assert recap["narrative"]["headline"] == "A steady year"
        assert recap["facts"]["messages"] == 6
