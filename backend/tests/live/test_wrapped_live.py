"""Live Phase 9 check: Gemini narrates a recap from synthetic deterministic facts."""

from __future__ import annotations

import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import Environment, Settings
from app.db.models import Chat, utcnow
from app.main import create_app

pytestmark = pytest.mark.live

if not Settings().ai_configured:
    pytest.skip("GEMINI_API_KEY not configured: live tests NOT RUN", allow_module_level=True)


def test_wrapped_narration_uses_computed_facts(tmp_path: Path) -> None:
    settings = Settings(app_env=Environment.TEST, data_dir=tmp_path / "data")
    start = datetime(2025, 4, 4, 17)
    lines = [
        f"{start + timedelta(minutes=i * 5):%d/%m/%Y, %H:%M} - {name}: {text}"
        for i, (name, text) in enumerate(
            [
                ("Asha", "Friday chai at five"),
                ("Ravi", "I will bring snacks"),
                ("Meena", "Cards are ready"),
            ]
        )
    ]
    with TestClient(create_app(settings)) as client:
        upload = client.post(
            "/api/chats?consent=true",
            content="\n".join(lines).encode(),
            headers={"Content-Type": "text/plain", "X-File-Name": "Fictional%20recap.txt"},
        )
        assert upload.status_code == 201, upload.text
        chat_id = upload.json()["id"]
        # This synthetic live fixture accepts Gemini disclosure without invoking stage 1.
        with client.app.state.db.session_factory() as session:  # type: ignore[attr-defined]
            chat = session.get(Chat, chat_id)
            assert chat is not None
            chat.ai_consent_at = utcnow()
            session.commit()
        response = client.post(f"/api/chats/{chat_id}/wrapped", json={"year": 2025})
        assert response.status_code == 202, response.text
        job_id = response.json()["job"]["id"]
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            job: dict[str, Any] = client.get(f"/api/jobs/{job_id}").json()
            if job["status"] in {"succeeded", "failed"}:
                break
            time.sleep(0.5)
        assert job["status"] == "succeeded", job
        recap = client.get(f"/api/chats/{chat_id}/wrapped", params={"year": 2025}).json()
        assert recap["facts"]["messages"] == 3
        assert recap["narrative"]["headline"].strip()
        assert recap["narrative"]["year_summary"].strip()
        assert recap["narrative"]["highlight"].strip()
