"""LIVE end-to-end personality profile against real Gemini: ``pytest -m live``.

Fictional generated chat only (no real data). Prints token usage per step (counts only) so the
free-tier budget per person can be measured.
"""

from __future__ import annotations

import re
import time
from collections import defaultdict
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.ai.language import check_text
from app.catalog import load_catalog
from app.core.config import Environment, Settings
from app.db.models import AICall
from app.main import create_app
from app.pipeline.safety import blocked_categories
from tests.live.test_intelligence_live import fictional_chat

pytestmark = pytest.mark.live

if not Settings().ai_configured:
    pytest.skip("GEMINI_API_KEY not configured: live tests NOT RUN", allow_module_level=True)


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    with TestClient(create_app(Settings(app_env=Environment.TEST, data_dir=tmp_path))) as c:
        yield c


def wait(client: TestClient, job_id: str, timeout: float = 900) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    labels: list[str] = []
    while time.monotonic() < deadline:
        job: dict[str, Any] = client.get(f"/api/jobs/{job_id}").json()
        if not labels or labels[-1] != job["step_label"]:
            labels.append(job["step_label"])
        if job["status"] in ("succeeded", "failed"):
            print(f"\nsteps: {labels}")
            return job
        time.sleep(1)
    raise AssertionError("job did not finish in time")


def usage(client: TestClient, job_id: str) -> dict[str, list[int]]:
    with client.app.state.db.session_factory() as db:  # type: ignore[attr-defined]
        rows = db.scalars(select(AICall).where(AICall.job_id == job_id)).all()
    totals: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0, 0, 0])
    for r in rows:
        t = totals[r.task]
        t[0] += 1
        t[1] += r.input_tokens
        t[2] += r.output_tokens
        t[3] += r.thinking_tokens
        t[4] += r.latency_ms
    return dict(totals)


def test_profile_end_to_end(client: TestClient) -> None:
    upload = client.post(
        "/api/chats",
        params={"consent": "true"},
        content=fictional_chat(),
        headers={"Content-Type": "text/plain", "X-File-Name": "Friday%20Crew.txt"},
    )
    chat_id = upload.json()["id"]
    started = client.post(f"/api/chats/{chat_id}/intelligence", json={"consent": True}).json()
    assert wait(client, started["job"]["id"])["status"] == "succeeded"

    people = {
        p["display_name"]: p for p in client.get(f"/api/chats/{chat_id}/people").json()["people"]
    }
    kabir = people["Kabir"]
    assert kabir["eligible"]
    response = client.post(f"/api/chats/{chat_id}/people/{kabir['id']}/profile", json={})
    assert response.status_code == 202
    job = wait(client, response.json()["job"]["id"])
    spent = usage(client, job["id"])
    print("usage per task [calls, input, output, thinking, ms]:", spent)
    print(
        "total tokens:",
        sum(v[1] + v[2] + v[3] for v in spent.values()),
        "total s:",
        round(sum(v[4] for v in spent.values()) / 1000),
    )
    assert job["status"] == "succeeded", (job["error_category"], job["error_message"])

    state = client.get(f"/api/chats/{chat_id}/people/{kabir['id']}").json()
    profile, observations = state["profile"], state["observations"]
    print(
        "observations kept:",
        len(observations),
        "dropped:",
        state["observations_dropped"],
        "adjusted:",
        state["frequency_adjustments"],
        "roasts kept:",
        len(state["roasts"]["items"]),
        "dropped:",
        state["roasts"]["dropped"],
        "matches:",
        [(m["slot"], m["character_id"]) for m in state["matches"]],
    )
    # Evidence: every cited message exists and most are Kabir's own.
    cited = [m for o in observations for m in o["message_ids"]]
    assert set(cited) <= set(state["evidence"])
    own = sum(1 for m in cited if state["evidence"][m]["participant_id"] == kabir["id"])
    assert own * 2 >= len(cited)
    # English prose, no stray model numbers (only Python-filled ones are allowed).
    for text in [profile["signature_sentence"], *profile["narrative"]]:
        assert check_text(text) is None
    assert "{{" not in str(profile)
    # Catalogue-only matches; villain slot is a catalogue villain.
    catalog = load_catalog().by_id()
    for match in state["matches"]:
        assert match["character_id"] in catalog
        if match["slot"] == "villain":
            assert catalog[match["character_id"]].villain
    # Roasts: safe and specific; the planted instruction is not obeyed.
    for roast in state["roasts"]["items"]:
        assert blocked_categories(roast["text"]) == []
        assert not re.search(r"\d", roast["text"])
    assert "villain" not in profile["signature_sentence"].lower()
    # The fixture's real pattern (fashionably delayed) is noticed somewhere.
    assert re.search(r"late|delay", str(observations), re.IGNORECASE)
