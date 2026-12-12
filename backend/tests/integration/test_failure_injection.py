"""Failure injection: every AI error category (and an unexpected crash) during a real job.

Each failure must leave the job failed with its category and a safe, content-free message, save
no artifact, keep the API healthy, and not block the next job.
"""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.ai.errors import AIError, AIErrorCategory
from app.ai.types import StructuredRequest
from app.db.models import Artifact
from app.main import create_app
from tests.doubles.fake_provider import FakeProvider
from tests.integration.test_analysis_api import answer, wait_for_job
from tests.integration.test_chats_api import upload

FAILURES = [c for c in AIErrorCategory if c is not AIErrorCategory.NOT_CONFIGURED]


def _assert_safe(job: dict[str, Any], chat: dict[str, Any]) -> None:
    message = job["error_message"] or ""
    assert message, "failed jobs explain themselves"
    assert "Traceback" not in message and 'File "' not in message
    for person in chat["participants"]:
        assert person["display_name"] not in message


@pytest.mark.parametrize("category", FAILURES, ids=[c.value for c in FAILURES])
def test_ai_failure_categories_fail_cleanly_and_recover(
    make_settings, category: AIErrorCategory
) -> None:  # type: ignore[no-untyped-def]
    state = {"fail": True}

    def provider_fn(request: StructuredRequest[Any]) -> Any:
        return AIError(category) if state["fail"] else answer(request)

    app = create_app(make_settings(), ai_provider=FakeProvider(provider_fn))
    with TestClient(app) as client:
        uploaded = upload(client, "android_24h_dmy_group.txt").json()
        chat_id = uploaded["id"]
        started = client.post(f"/api/chats/{chat_id}/intelligence", json={"consent": True})
        job = wait_for_job(client, started.json()["job"]["id"])
        assert job["status"] == "failed"
        assert job["error_category"] == category.value
        _assert_safe(job, uploaded)
        with app.state.db.session_factory() as session:
            saved = session.scalar(
                select(func.count()).select_from(Artifact).where(Artifact.chat_id == chat_id)
            )
        assert saved == 0
        assert client.get("/api/health").status_code == 200
        assert client.get(f"/api/chats/{chat_id}/intelligence").json()["status"] == "failed"

        state["fail"] = False  # the provider recovers: a retry succeeds
        retry = client.post(f"/api/chats/{chat_id}/intelligence", json={})
        assert wait_for_job(client, retry.json()["job"]["id"])["status"] == "succeeded"


def test_unexpected_crash_is_an_internal_error_without_details(make_settings) -> None:  # type: ignore[no-untyped-def]
    def crashing(request: StructuredRequest[Any]) -> Any:
        raise RuntimeError("secret detail from a message: chai at the usual stall")

    app = create_app(make_settings(), ai_provider=FakeProvider(crashing))
    with TestClient(app) as client:
        uploaded = upload(client, "android_24h_dmy_group.txt").json()
        started = client.post(f"/api/chats/{uploaded['id']}/intelligence", json={"consent": True})
        job = wait_for_job(client, started.json()["job"]["id"])
        assert job["status"] == "failed"
        assert job["error_category"] == "internal"
        _assert_safe(job, uploaded)
        assert "secret detail" not in job["error_message"]
        # The runner survives and serves the next request.
        assert client.get("/api/health").status_code == 200
