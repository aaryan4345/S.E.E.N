from __future__ import annotations

import asyncio
import time
from collections.abc import Iterator
from datetime import datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.ai.errors import AIError, AIErrorCategory
from app.ai.types import StructuredRequest
from app.api.routes import analysis as analysis_routes
from app.api.routes import chats as chats_routes
from app.db.models import Artifact, ChatAnalyticsRow, Job
from app.jobs.runner import JobRunner
from app.main import create_app
from app.pipeline.intelligence_schema import ConversationIntelligence
from tests.doubles.fake_provider import FakeProvider
from tests.integration.test_chats_api import upload


def visible_ids(request: StructuredRequest[Any]) -> list[str]:
    """Message IDs present in the prompt (the fake 'model' cites only what it was shown)."""
    import re

    return re.findall(r'"id":"(m\d+)"', request.user) or re.findall(r'"(m\d+)"', request.user)


def answer(request: StructuredRequest[Any]) -> ConversationIntelligence:
    ids = visible_ids(request)
    return ConversationIntelligence.model_validate(
        {
            "overview": "Friends plan a trip and tease each other about being late.",
            "topics": [{"label": "Trip", "description": "Planning.", "message_ids": ids[:2]}],
            "incidents": [],
            "running_jokes": [
                {
                    "title": "Always late",
                    "description": "Teasing about lateness.",
                    "origin_message_id": ids[0],
                    "message_ids": ids[:3],
                }
            ],
            "references": [],
            "nicknames": [
                {
                    "nickname": "Netflix wali",
                    "participant_id": "p1",
                    "description": "Teasing nickname.",
                    "message_ids": ids[:1],
                }
            ],
            "traditions": [],
            "interaction_patterns": [],
            "periods": [],
            "uncertainties": [],
        }
    )


def make_client(
    make_settings, provider: FakeProvider | None, **settings: Any
) -> Iterator[TestClient]:  # type: ignore[no-untyped-def]
    app = create_app(make_settings(**settings), ai_provider=provider)
    if provider is None:
        app.state.ai_provider = None
    with TestClient(app) as client:
        yield client


def wait_for_job(client: TestClient, job_id: str, timeout: float = 10) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        job = client.get(f"/api/jobs/{job_id}").json()
        if job["status"] in ("succeeded", "failed"):
            return job  # type: ignore[no-any-return]
        time.sleep(0.05)
    raise AssertionError("job did not finish")


@pytest.fixture
def provider() -> FakeProvider:
    return FakeProvider(answer)


@pytest.fixture
def client(make_settings, provider) -> Iterator[TestClient]:  # type: ignore[no-untyped-def]
    yield from make_client(make_settings, provider)


def long_chat(messages: int = 300) -> bytes:
    start = datetime(2024, 1, 1, 9)
    lines = []
    for i in range(messages):
        t = start + timedelta(minutes=13 * i)
        who = ["Asha", "Ravi", "Meena"][i % 3]
        lines.append(f"{t:%d/%m/%Y, %H:%M} - {who}: message {i} about the weekend plan and snacks")
    return ("\n".join(lines) + "\n").encode()


# --- statistics ---------------------------------------------------------------------------


def test_stats_are_computed_and_cached(client: TestClient) -> None:
    chat_id = upload(client, "android_24h_dmy_group.txt").json()["id"]
    first = client.get(f"/api/chats/{chat_id}/stats")
    assert first.status_code == 200
    body = first.json()
    detail = client.get(f"/api/chats/{chat_id}").json()
    assert body["totals"]["participant_messages"] == detail["participant_message_count"]
    assert {p["id"] for p in body["participants"]} == {p["id"] for p in detail["participants"]}
    assert sum(body["by_hour"]) == body["totals"]["participant_messages"]
    assert client.get(f"/api/chats/{chat_id}/stats").json() == body  # served from cache


def test_upload_precomputes_stats(client: TestClient) -> None:
    chat_id = upload(client, "android_24h_dmy_group.txt").json()["id"]
    with client.app.state.db.session_factory() as session:  # type: ignore[attr-defined]
        assert session.get(ChatAnalyticsRow, chat_id) is not None


def test_large_chat_stats_are_computed_in_the_background(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(analysis_routes, "INLINE_STATS_MAX_MESSAGES", 0)
    monkeypatch.setattr(chats_routes, "precompute_analytics", lambda *_: None)  # skip upload's
    chat_id = upload(client, "android_24h_dmy_group.txt").json()["id"]
    pending = client.get(f"/api/chats/{chat_id}/stats")
    assert pending.status_code == 202
    assert pending.json()["status"] == "computing"
    # The background task runs once the 202 is sent; the next poll gets the result.
    ready = client.get(f"/api/chats/{chat_id}/stats")
    assert ready.status_code == 200
    assert ready.json()["totals"]["participant_messages"] > 0


# --- stage 1 ------------------------------------------------------------------------------


def test_intelligence_requires_ai_consent(client: TestClient, provider: FakeProvider) -> None:
    chat_id = upload(client, "android_24h_dmy_group.txt").json()["id"]
    state = client.get(f"/api/chats/{chat_id}/intelligence").json()
    assert (state["status"], state["ai_available"], state["ai_consent_at"]) == (
        "not_started",
        True,
        None,
    )
    refused = client.post(f"/api/chats/{chat_id}/intelligence", json={"consent": False})
    assert refused.status_code == 400
    assert refused.json()["error"]["category"] == "consent_required"
    assert provider.requests == []


def test_intelligence_runs_once_and_is_cached(client: TestClient, provider: FakeProvider) -> None:
    chat_id = upload(client, "android_24h_dmy_group.txt").json()["id"]
    started = client.post(f"/api/chats/{chat_id}/intelligence", json={"consent": True})
    assert started.status_code == 202
    job = wait_for_job(client, started.json()["job"]["id"])
    assert job["status"] == "succeeded" and job["progress_done"] == job["progress_total"]

    state = client.get(f"/api/chats/{chat_id}/intelligence").json()
    assert state["status"] == "ready" and state["ai_consent_at"]
    result = state["result"]
    assert result["parts"] == 1 and result["data"]["nicknames"][0]["nickname"] == "Netflix wali"
    # Evidence is re-read from the database, never generated.
    cited = result["data"]["running_jokes"][0]["message_ids"]
    assert set(cited) <= set(result["evidence"])
    messages = client.get(f"/api/chats/{chat_id}/messages", params={"limit": 200}).json()["items"]
    by_id = {m["id"]: m["text"] for m in messages}
    assert all(result["evidence"][i]["text"] == by_id[i] for i in cited)

    # Consent is remembered; a second request is a cache hit with no new job or AI call.
    again = client.post(f"/api/chats/{chat_id}/intelligence", json={})
    assert again.status_code == 200 and again.json()["status"] == "ready"
    assert provider.tasks() == ["conversation_intelligence_part"]


def test_long_chat_is_split_then_merged(make_settings) -> None:  # type: ignore[no-untyped-def]
    provider = FakeProvider(answer)
    for client in make_client(
        make_settings, provider, intelligence_chunk_tokens=3_000, intelligence_overlap_messages=5
    ):
        chat_id = upload(client, data=long_chat(), filename="long.txt").json()["id"]
        job = client.post(f"/api/chats/{chat_id}/intelligence", json={"consent": True}).json()
        done = wait_for_job(client, job["job"]["id"])
        assert done["status"] == "succeeded"
        parts = provider.tasks().count("conversation_intelligence_part")
        assert parts > 1 and provider.tasks()[-1] == "conversation_intelligence_merge"
        assert done["progress_total"] == parts + 1
        # Each part only saw its own messages plus the overlap context.
        first_prompt = provider.requests[0].user
        assert '"id":"m0"' in first_prompt and '"id":"m299"' not in first_prompt
        assert '"ctx":true' in provider.requests[1].user
        state = client.get(f"/api/chats/{chat_id}/intelligence").json()
        assert state["result"]["parts"] == parts


def test_failed_job_is_reported_and_retry_reuses_finished_parts(make_settings) -> None:  # type: ignore[no-untyped-def]
    calls = {"n": 0}

    def flaky(request: StructuredRequest[Any]) -> ConversationIntelligence | AIError:
        calls["n"] += 1
        if calls["n"] == 2:  # second part fails with an exhausted daily quota
            return AIError(AIErrorCategory.QUOTA_EXHAUSTED)
        return answer(request)

    provider = FakeProvider(flaky)
    for client in make_client(
        make_settings, provider, intelligence_chunk_tokens=3_000, intelligence_overlap_messages=5
    ):
        chat_id = upload(client, data=long_chat(), filename="long.txt").json()["id"]
        first = client.post(f"/api/chats/{chat_id}/intelligence", json={"consent": True}).json()
        failed = wait_for_job(client, first["job"]["id"])
        assert failed["status"] == "failed"
        assert failed["error_category"] == "quota_exhausted"
        assert "used up its AI allowance" in failed["error_message"]
        assert client.get(f"/api/chats/{chat_id}/intelligence").json()["status"] == "failed"

        retry = client.post(f"/api/chats/{chat_id}/intelligence", json={})
        assert retry.status_code == 202
        assert wait_for_job(client, retry.json()["job"]["id"])["status"] == "succeeded"
        prompts = [r.user for r in provider.requests]
        # Part 1 succeeded in the first run and was cached: its prompt was sent exactly once,
        # while the failed part 2 was sent twice (failed attempt + retry).
        assert prompts.count(prompts[0]) == 1
        assert prompts.count(prompts[1]) == 2


def test_invented_message_ids_fail_the_job_and_save_nothing(make_settings) -> None:  # type: ignore[no-untyped-def]
    def inventing(request: StructuredRequest[Any]) -> ConversationIntelligence:
        result = answer(request)
        result.topics[0].message_ids = ["m99999"]
        return result

    for client in make_client(make_settings, FakeProvider(inventing)):
        chat_id = upload(client, "android_24h_dmy_group.txt").json()["id"]
        job = client.post(f"/api/chats/{chat_id}/intelligence", json={"consent": True}).json()
        done = wait_for_job(client, job["job"]["id"])
        assert (done["status"], done["error_category"]) == ("failed", "invalid_output")
        db = client.app.state.db  # type: ignore[attr-defined]
        with db.session_factory() as session:
            assert session.scalar(select(func.count()).select_from(Artifact)) == 0


def test_ai_unavailable_without_a_provider(make_settings) -> None:  # type: ignore[no-untyped-def]
    for client in make_client(make_settings, None):
        chat_id = upload(client, "android_24h_dmy_group.txt").json()["id"]
        assert client.get(f"/api/chats/{chat_id}/intelligence").json()["ai_available"] is False
        refused = client.post(f"/api/chats/{chat_id}/intelligence", json={"consent": True})
        assert refused.status_code == 503
        assert refused.json()["error"]["category"] == "ai_unavailable"


def test_jobs_are_private_to_their_owner(make_settings, provider: FakeProvider) -> None:  # type: ignore[no-untyped-def]
    app = create_app(make_settings(), ai_provider=provider)
    with TestClient(app) as alice, TestClient(app) as mallory:
        chat_id = upload(alice, "android_24h_dmy_group.txt").json()["id"]
        job_id = alice.post(f"/api/chats/{chat_id}/intelligence", json={"consent": True}).json()[
            "job"
        ]["id"]
        mallory.get("/api/session")
        assert mallory.get(f"/api/jobs/{job_id}").status_code == 404
        assert mallory.get(f"/api/chats/{chat_id}/stats").status_code == 404
        assert (
            mallory.post(f"/api/chats/{chat_id}/intelligence", json={"consent": True}).status_code
            == 404
        )


def test_restart_marks_running_jobs_failed(make_settings) -> None:  # type: ignore[no-untyped-def]
    for client in make_client(make_settings, FakeProvider(answer)):
        chat_id = upload(client, "android_24h_dmy_group.txt").json()["id"]
        db = client.app.state.db  # type: ignore[attr-defined]
        with db.session_factory() as session:
            session.add(Job(chat_id=chat_id, kind="conversation_intelligence", status="running"))
            session.commit()

        async def restart(db: Any = db) -> None:
            runner = JobRunner(db, {})
            await runner.start()
            await runner.stop()

        asyncio.run(restart())
        with db.session_factory() as session:
            job = session.scalar(select(Job).where(Job.status == "failed"))
        assert job is not None and job.error_category == "interrupted"


def test_runner_runs_independent_jobs_together_but_dependent_ones_in_turn(make_settings) -> None:  # type: ignore[no-untyped-def]
    """Different chats or kinds overlap; two profile/roast jobs of one chat never do."""
    for client in make_client(make_settings, FakeProvider(answer)):
        first = upload(client, "android_24h_dmy_group.txt").json()["id"]
        second = upload(client, "android_24h_dmy_group.txt").json()["id"]
        db = client.app.state.db  # type: ignore[attr-defined]
    # The app (and its own runner) has shut down; only the runner under test picks these up.
    with db.session_factory() as session:
        for chat_id, kind in [
            (first, "participant_profile"),
            (first, "participant_roasts"),  # same chat, shares the "people" lane
            (second, "participant_profile"),  # another chat: may overlap
            (first, "group_analysis"),  # another kind: may overlap
        ]:
            session.add(Job(chat_id=chat_id, kind=kind, status="queued"))
        session.commit()

    running: list[tuple[str, str]] = []
    overlaps: list[set[tuple[str, str]]] = []

    def handler(kind: str) -> Any:
        async def run(ctx: Any) -> None:
            entry = (ctx.job.chat_id, kind)
            running.append(entry)
            overlaps.append(set(running))
            await asyncio.sleep(0.05)
            running.remove(entry)

        return run

    kinds = ["participant_profile", "participant_roasts", "group_analysis"]

    async def go(db: Any = db) -> None:
        runner = JobRunner(db, {k: handler(k) for k in kinds}, idle_poll_s=0.01, concurrency=3)
        await runner.start()
        for _ in range(200):
            await asyncio.sleep(0.01)
            with db.session_factory() as session:
                left = session.scalar(
                    select(func.count()).select_from(Job).where(Job.status != "succeeded")
                )
            if left == 0:
                break
        await runner.stop()

    asyncio.run(go())
    with db.session_factory() as session:
        statuses = list(session.scalars(select(Job.status)))
    assert statuses.count("succeeded") == 4
    assert max(len(s) for s in overlaps) == 3  # independent jobs did run together
    for seen in overlaps:
        assert not {(first, "participant_profile"), (first, "participant_roasts")} <= seen
