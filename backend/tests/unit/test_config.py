from __future__ import annotations

import pytest
from pydantic import SecretStr

from app.core.config import ConfigurationError, Environment


def test_ai_not_configured_without_key(make_settings) -> None:  # type: ignore[no-untyped-def]
    assert make_settings().ai_configured is False
    assert make_settings(gemini_api_key=SecretStr("   ")).ai_configured is False


def test_ai_configured_with_key(make_settings) -> None:  # type: ignore[no-untyped-def]
    assert make_settings(gemini_api_key=SecretStr("test-key")).ai_configured is True


def test_production_requires_key_and_secure_cookie(make_settings) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(ConfigurationError) as exc_info:
        make_settings(app_env=Environment.PRODUCTION)
    assert "GEMINI_API_KEY is required" in str(exc_info.value)

    with pytest.raises(ConfigurationError, match="SESSION_COOKIE_SECURE"):
        make_settings(
            app_env=Environment.PRODUCTION,
            gemini_api_key=SecretStr("k"),
            session_cookie_secure=False,
        )


def test_production_defaults_secure_cookie(make_settings) -> None:  # type: ignore[no-untyped-def]
    settings = make_settings(app_env=Environment.PRODUCTION, gemini_api_key=SecretStr("k"))
    assert settings.session_cookie_secure is True


def test_secret_never_in_repr(make_settings) -> None:  # type: ignore[no-untyped-def]
    secret = "super-secret-value-123"
    settings = make_settings(gemini_api_key=SecretStr(secret))
    assert secret not in repr(settings)
    assert secret not in str(settings.model_dump())


def test_default_database_is_sqlite_in_data_dir(make_settings, tmp_path) -> None:  # type: ignore[no-untyped-def]
    url = make_settings().resolved_database_url
    assert url == f"sqlite:///{tmp_path / 'data' / 'chat_universe.db'}"
