"""Live Phase 7 check on a generated fictional group chat; uses real Gemini."""

from __future__ import annotations

import time
from collections.abc import Iterator
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import Environment, Settings
from app.db.models import AICall
from app.main import create_app

pytestmark = pytest.mark.live

if not Settings().ai_configured:
    pytest.skip("GEMINI_API_KEY not configured: live tests NOT RUN", allow_module_level=True)


@pytest.fixture
def live_client(tmp_path: Path) -> Iterator[TestClient]:
    settings = Settings(app_env=Environment.TEST, data_dir=tmp_path / "data")
    with TestClient(create_app(settings)) as client:
        yield client


def _wait(client: TestClient, job_id: str) -> dict[str, Any]:
    deadline = time.monotonic() + 600
    while time.monotonic() < deadline:
        job: dict[str, Any] = client.get(f"/api/jobs/{job_id}").json()
        if job["status"] in ("succeeded", "failed"):
            return job
        time.sleep(1)
    raise AssertionError("Phase 7 job did not finish in time")


def _start_and_wait(client: TestClient, chat_id: str, config: dict[str, str]) -> dict[str, Any]:
    response = client.post(f"/api/chats/{chat_id}/universe", json={"config": config})
    assert response.status_code == 202, response.text
    job = _wait(client, response.json()["job"]["id"])
    assert job["status"] == "succeeded", job
    return client.get(
        f"/api/chats/{chat_id}/universe",
        params={"kind": config["kind"], "tone": config["tone"]},
    ).json()


def _ai_tasks(client: TestClient) -> list[str]:
    with client.app.state.db.session_factory() as session:  # type: ignore[attr-defined]
        rows = session.scalars(select(AICall.task).order_by(AICall.id)).all()
    return list(rows)


def test_two_universes_reuse_map_and_group_stages(live_client: TestClient) -> None:
    start = datetime(2025, 4, 4, 17)
    exchanges = [
        ("Asha", "Friday chai at the usual stall? 5 pm"),
        ("Ravi", "Obviously, Friday chai is sacred."),
        ("Meena", "Asha has spoken; I will bring the cards."),
        ("Kabir", "I will be fashionably delayed."),
        ("Asha", "The kettle is still broken, so bring a flask."),
        ("Ravi", "Kettle number four has retired."),
        ("Meena", "This is becoming a whole kettle saga."),
        ("Kabir", "Can we book the table before the kettle gets a spin-off?"),
        ("Asha", "Booked for five."),
        ("Ravi", "I can bring snacks."),
        ("Meena", "I will bring the cards and score sheet."),
        ("Kabir", "I will try to arrive before the finale."),
    ]
    lines = [
        f"{start + timedelta(minutes=i):%d/%m/%Y, %H:%M} - {name}: {message}"
        for i, (name, message) in enumerate(exchanges)
    ]
    uploaded = live_client.post(
        "/api/chats?consent=true",
        content="\n".join(lines).encode(),
        headers={"Content-Type": "text/plain", "X-File-Name": "Friday%20crew.txt"},
    )
    assert uploaded.status_code == 201, uploaded.text
    chat_id = uploaded.json()["id"]

    map_job = live_client.post(f"/api/chats/{chat_id}/intelligence", json={"consent": True}).json()[
        "job"
    ]
    assert _wait(live_client, map_job["id"])["status"] == "succeeded"
    group = live_client.post(f"/api/chats/{chat_id}/group")
    assert group.status_code == 202, group.text
    assert _wait(live_client, group.json()["job"]["id"])["status"] == "succeeded"
    before = _ai_tasks(live_client)

    for config in (
        {"kind": "anime", "tone": "balanced", "custom_name": ""},
        {"kind": "sitcom", "tone": "comedy", "custom_name": ""},
    ):
        result = _start_and_wait(live_client, chat_id, config)
        assert result["status"] == "ready"
        data = result["result"]["data"]
        assert {item["participant_id"] for item in data["cast"]} == {"p1", "p2", "p3", "p4"}
        assert len(data["episodes"]) >= 3
        assert len(data["compatibility"]) >= 5
        for person in data["cast"]:
            assert person["qa_verdict"] in {"VALID", "WEAK_EVIDENCE"}
            assert set(person["message_ids"]).issubset(result["result"]["evidence"])
    after = _ai_tasks(live_client)
    assert after.count("conversation_intelligence_part") == before.count(
        "conversation_intelligence_part"
    )
    assert after.count("group_analysis") == before.count("group_analysis")
    assert after.count("group_claim_qa") == before.count("group_claim_qa")
    assert after.count("universe_creation") == before.count("universe_creation") + 2
