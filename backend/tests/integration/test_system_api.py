from __future__ import annotations

import json
import logging

from fastapi import APIRouter
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import inspect, select

from app.db.models import BrowserSession
from app.main import create_app
from app.services.sessions import hash_token


def test_health_ok_without_ai(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "ok"
    assert body["ai_configured"] is False
    assert body["environment"] == "test"
    assert response.headers["x-request-id"]


def test_health_reports_ai_configured_without_leaking_key(make_settings) -> None:  # type: ignore[no-untyped-def]
    secret = "abc-secret-gemini-key"
    app = create_app(make_settings(gemini_api_key=SecretStr(secret)))
    with TestClient(app) as test_client:
        response = test_client.get("/api/health")
    assert response.json()["ai_configured"] is True
    assert secret not in response.text


def test_migrations_create_sessions_table(client: TestClient) -> None:
    engine = client.app.state.db.engine  # type: ignore[attr-defined]
    tables = inspect(engine).get_table_names()
    assert "sessions" in tables
    assert "alembic_version" in tables


def test_session_cookie_created_once_and_reused(client: TestClient) -> None:
    first = client.get("/api/session")
    assert first.status_code == 200
    cookie_header = first.headers["set-cookie"]
    assert "cu_session=" in cookie_header
    assert "HttpOnly" in cookie_header
    assert "samesite=lax" in cookie_header.lower()
    token = client.cookies.get("cu_session")
    assert token

    second = client.get("/api/session")
    assert second.status_code == 200
    assert "set-cookie" not in second.headers  # existing session reused

    with client.app.state.db.session_factory() as db:  # type: ignore[attr-defined]
        records = db.scalars(select(BrowserSession)).all()
    assert len(records) == 1
    assert records[0].token_hash == hash_token(token)
    assert records[0].token_hash != token  # raw token is never stored


def test_unknown_cookie_gets_new_session(client: TestClient) -> None:
    response = client.get("/api/session", headers={"Cookie": "cu_session=forged-or-expired"})
    assert response.status_code == 200
    issued = response.headers["set-cookie"].split(";")[0].removeprefix("cu_session=")
    assert issued and issued != "forged-or-expired"


def test_unknown_route_returns_safe_404(client: TestClient) -> None:
    response = client.get("/api/does-not-exist")
    assert response.status_code == 404
    error = response.json()["error"]
    assert error["category"] == "not_found"
    assert error["request_id"] == response.headers["x-request-id"]


def test_unhandled_error_is_safe_and_logged_without_message(make_settings, caplog) -> None:  # type: ignore[no-untyped-def]
    app = create_app(make_settings())
    boom = APIRouter()

    @boom.get("/api/boom")
    def _boom() -> None:
        raise RuntimeError("private message text that must not leak")

    app.include_router(boom)
    with (
        TestClient(app, raise_server_exceptions=False) as test_client,
        caplog.at_level(logging.INFO),
    ):
        response = test_client.get("/api/boom")

    assert response.status_code == 500
    error = response.json()["error"]
    assert error["category"] == "internal_error"
    assert error["request_id"] == response.headers["x-request-id"]
    assert "private message text" not in response.text

    formatter = next(
        h.formatter for h in logging.getLogger().handlers if h.get_name() == "chat-universe-json"
    )
    assert formatter is not None
    error_lines = [
        json.loads(formatter.format(r)) for r in caplog.records if r.name == "app.request"
    ]
    rendered = json.dumps(error_lines)
    assert "private message text" not in rendered
    failure = next(line for line in error_lines if line.get("exc_type") == "RuntimeError")
    assert failure["request_id"] == error["request_id"]


def test_validation_errors_do_not_echo_input(make_settings) -> None:  # type: ignore[no-untyped-def]
    app = create_app(make_settings())
    router = APIRouter()

    @router.get("/api/echo")
    def _echo(count: int) -> dict[str, int]:
        return {"count": count}

    app.include_router(router)
    with TestClient(app) as test_client:
        response = test_client.get("/api/echo", params={"count": "my-private-text"})
    assert response.status_code == 422
    assert "my-private-text" not in response.text
    assert json.loads(response.text)["error"]["category"] == "validation_error"


def test_incoming_request_id_is_sanitised(client: TestClient) -> None:
    response = client.get("/api/health", headers={"X-Request-ID": "bad id\nwith newline"})
    assert response.headers["x-request-id"] != "bad id\nwith newline"
    good = client.get("/api/health", headers={"X-Request-ID": "abcdef12-3456"})
    assert good.headers["x-request-id"] == "abcdef12-3456"


def test_public_config_exposes_limits_only(make_settings) -> None:  # type: ignore[no-untyped-def]
    app = create_app(
        make_settings(max_upload_mb=20, data_retention_days=3, gemini_api_key=SecretStr("k-123"))
    )
    with TestClient(app) as test_client:
        response = test_client.get("/api/config")
    assert response.json() == {
        "max_upload_mb": 20,
        "data_retention_days": 3,
        "ai_configured": True,
        "ai_tier": "free",
    }
    assert "k-123" not in response.text
