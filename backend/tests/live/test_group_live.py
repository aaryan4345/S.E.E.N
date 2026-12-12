"""Live Phase 6 check using only a small generated fictional chat."""

from __future__ import annotations

import time
from collections.abc import Iterator
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import Environment, Settings
from app.main import create_app

pytestmark = pytest.mark.live

if not Settings().ai_configured:
    pytest.skip("GEMINI_API_KEY not configured: live tests NOT RUN", allow_module_level=True)


@pytest.fixture
def live_client(tmp_path: Path) -> Iterator[TestClient]:
    settings = Settings(app_env=Environment.TEST, data_dir=tmp_path / "data")
    with TestClient(create_app(settings)) as client:
        yield client


def wait(client: TestClient, job_id: str) -> dict[str, Any]:
    deadline = time.monotonic() + 600
    while time.monotonic() < deadline:
        job: dict[str, Any] = client.get(f"/api/jobs/{job_id}").json()
        if job["status"] in ("succeeded", "failed"):
            return job
        time.sleep(1)
    raise AssertionError("Phase 6 job did not finish in time")


def test_group_and_pair_analysis_with_fictional_chat(live_client: TestClient) -> None:
    start = datetime(2025, 4, 4, 17)
    lines = [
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
    export = "\n".join(
        f"{start + timedelta(minutes=i):%d/%m/%Y, %H:%M} - {name}: {text}"
        for i, (name, text) in enumerate(lines)
    )
    uploaded = live_client.post(
        "/api/chats?consent=true",
        content=export.encode(),
        headers={"Content-Type": "text/plain", "X-File-Name": "Friday%20chat.txt"},
    )
    assert uploaded.status_code == 201, uploaded.text
    chat_id = uploaded.json()["id"]

    map_job = live_client.post(f"/api/chats/{chat_id}/intelligence", json={"consent": True}).json()[
        "job"
    ]
    assert wait(live_client, map_job["id"])["status"] == "succeeded"

    group = live_client.post(f"/api/chats/{chat_id}/group")
    assert group.status_code == 202, group.text
    assert wait(live_client, group.json()["job"]["id"])["status"] == "succeeded"
    result = live_client.get(f"/api/chats/{chat_id}/group").json()["result"]
    assert result and result["evidence"]
    cited = {
        mid
        for section in ("dynamics", "collective_humour", "roles", "awards")
        for claim in result["data"][section]
        for mid in claim["message_ids"]
    }
    assert cited and cited <= set(result["evidence"])
    assert all("popular" not in claim["text"].lower() for claim in result["data"]["awards"])

    pair = live_client.post(
        f"/api/chats/{chat_id}/pairs", json={"participant_a": "p1", "participant_b": "p2"}
    )
    assert pair.status_code == 202, pair.text
    assert wait(live_client, pair.json()["job"]["id"])["status"] == "succeeded"
    pair_result = live_client.get(
        f"/api/chats/{chat_id}/pairs", params={"participant_a": "p1", "participant_b": "p2"}
    ).json()["result"]
    assert pair_result and pair_result["evidence"]
    pair_ids = {
        mid
        for claim in [
            pair_result["data"]["dynamic"],
            *pair_result["data"]["similarities"],
            *pair_result["data"]["differences"],
            pair_result["data"]["collaboration"],
        ]
        for mid in claim["message_ids"]
    }
    assert pair_ids and pair_ids <= set(pair_result["evidence"])
