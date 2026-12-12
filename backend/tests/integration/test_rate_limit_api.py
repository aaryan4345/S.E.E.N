"""Rate limits apply per session and per IP, return a safe 429, and can't be reset by cookies."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import create_app
from tests.integration.test_chats_api import upload


def test_upload_limit_per_session(make_settings) -> None:  # type: ignore[no-untyped-def]
    settings = make_settings(rate_limit_uploads_per_hour=2, rate_limit_ip_multiplier=10)
    with TestClient(create_app(settings)) as client:
        client.get("/api/chats")  # establish the session cookie (a cookie-less first request
        # only counts towards the per-IP limit)
        assert upload(client).status_code == 201
        assert upload(client).status_code == 201
        blocked = upload(client)
        assert blocked.status_code == 429
        body = blocked.json()["error"]
        assert body["category"] == "rate_limited"
        assert body["request_id"] == blocked.headers["x-request-id"]
        assert body["details"]["limit"] == "upload"
        assert int(blocked.headers["retry-after"]) > 0
        # Reading data is unaffected.
        assert client.get("/api/chats").status_code == 200


def test_clearing_cookies_hits_the_ip_limit(make_settings) -> None:  # type: ignore[no-untyped-def]
    settings = make_settings(rate_limit_uploads_per_hour=1, rate_limit_ip_multiplier=2)
    with TestClient(create_app(settings)) as client:
        assert upload(client).status_code == 201
        client.cookies.clear()
        assert upload(client).status_code == 201
        client.cookies.clear()
        assert upload(client).status_code == 429


def test_ai_limit_counts_job_starts(make_settings) -> None:  # type: ignore[no-untyped-def]
    settings = make_settings(rate_limit_ai_per_hour=1)
    with TestClient(create_app(settings)) as client:
        chat_id = upload(client).json()["id"]
        first = client.post(f"/api/chats/{chat_id}/intelligence", json={"consent": True})
        assert first.status_code != 429  # AI is not configured in tests: a 503, but counted
        second = client.post(f"/api/chats/{chat_id}/intelligence", json={"consent": True})
        assert second.status_code == 429
        assert second.json()["error"]["details"]["limit"] == "ai"


def test_forwarded_for_uses_trusted_hops_from_the_right(make_settings) -> None:  # type: ignore[no-untyped-def]
    # (hops, first header, second header, expected status of the second upload)
    cases = [
        (0, "203.0.113.1", "203.0.113.2", 429),  # header ignored: same socket IP
        (1, "198.51.100.7", "198.51.100.8", 201),  # the edge proxy's entry differs
        # A forged left-most entry can't escape: the proxy-appended entry is the same.
        (1, "1.1.1.1, 198.51.100.7", "2.2.2.2, 198.51.100.7", 429),
        (2, "198.51.100.7, 10.0.0.2", "198.51.100.9, 10.0.0.2", 201),
    ]
    for hops, first, second, expected in cases:
        settings = make_settings(
            rate_limit_uploads_per_hour=1, rate_limit_ip_multiplier=1, trusted_proxy_hops=hops
        )
        with TestClient(create_app(settings)) as client:
            client.headers["X-Forwarded-For"] = first
            assert upload(client).status_code == 201
            client.cookies.clear()
            client.headers["X-Forwarded-For"] = second
            assert upload(client).status_code == expected, (hops, first, second)


def test_request_flood_limit_spares_health(make_settings) -> None:  # type: ignore[no-untyped-def]
    with TestClient(create_app(make_settings(rate_limit_requests_per_minute=10))) as client:
        statuses = [client.get("/api/chats").status_code for _ in range(12)]
        assert statuses[:10] == [200] * 10
        assert statuses[10:] == [429, 429]
        assert client.get("/api/health").status_code == 200


def test_rate_limit_can_be_disabled(make_settings) -> None:  # type: ignore[no-untyped-def]
    settings = make_settings(rate_limit_enabled=False, rate_limit_uploads_per_hour=1)
    with TestClient(create_app(settings)) as client:
        assert upload(client).status_code == 201
        assert upload(client).status_code == 201


def test_api_responses_are_not_cached_or_sniffed(make_settings) -> None:  # type: ignore[no-untyped-def]
    with TestClient(create_app(make_settings())) as client:
        for response in (client.get("/api/chats"), client.get("/api/chats/missing")):
            assert response.headers["cache-control"] == "no-store"
            assert response.headers["x-content-type-options"] == "nosniff"
