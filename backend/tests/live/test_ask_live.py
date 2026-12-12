"""Live Phase 10 check on a synthetic chat; citations must refer to retrieved chat lines."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Environment, Settings
from app.main import create_app

pytestmark = pytest.mark.live

if not Settings().ai_configured:
    pytest.skip("GEMINI_API_KEY not configured: live tests NOT RUN", allow_module_level=True)


def test_live_ask_answers_from_retrieved_synthetic_messages(tmp_path: Path) -> None:
    settings = Settings(app_env=Environment.TEST, data_dir=tmp_path / "data")
    start = datetime(2025, 4, 4, 17)
    lines = [
        ("Asha", "Let's meet at the riverside cafe on Saturday."),
        ("Ravi", "I can bring the board game."),
        ("Meena", "Saturday works for me."),
        ("Asha", "The booking is under the name Maya."),
    ]
    export = "\n".join(
        f"{start + timedelta(minutes=5 * index):%d/%m/%Y, %H:%M} - {name}: {message}"
        for index, (name, message) in enumerate(lines)
    )
    with TestClient(create_app(settings)) as client:
        uploaded = client.post(
            "/api/chats?consent=true",
            content=export.encode(),
            headers={"Content-Type": "text/plain", "X-File-Name": "Fictional%20meeting.txt"},
        )
        assert uploaded.status_code == 201, uploaded.text
        chat_id = uploaded.json()["id"]
        response = client.post(
            f"/api/chats/{chat_id}/ask",
            json={"question": "Where did we agree to meet?", "consent": True},
        )
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["not_found"] is False, result
        assert result["citations"]
        assert set(result["citations"]) == set(result["evidence"])
        assert all(citation.startswith("m") for citation in result["citations"])
