from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Environment, Settings
from app.main import create_app


@pytest.fixture
def make_settings(tmp_path: Path):  # type: ignore[no-untyped-def]
    def _make(**overrides: object) -> Settings:
        values: dict[str, object] = {
            "app_env": Environment.TEST,
            "data_dir": tmp_path / "data",
            "gemini_api_key": None,
            "_env_file": None,  # never read the developer's backend/.env in tests
        }
        values.update(overrides)
        return Settings(**values)  # type: ignore[arg-type]

    return _make


@pytest.fixture
def client(make_settings) -> Iterator[TestClient]:  # type: ignore[no-untyped-def]
    app = create_app(make_settings())
    with TestClient(app) as test_client:
        yield test_client
