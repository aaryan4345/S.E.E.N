"""Deleted chat content must not remain anywhere on disk (DB file, WAL, search index, stats).

A unique marker is uploaded in a synthetic chat, measured (so it is cached as a recurring phrase
and indexed for search), deleted through each deletion path, and every file under the data
directory is then scanned byte by byte for it.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.db.models import Chat, utcnow
from app.main import create_app
from app.services.chats import purge_expired_chats
from tests.integration.test_chats_api import upload

MARKER = "zqxmarkerword"
EXPORT = "\n".join(
    [
        f"01/02/2024, 10:00 - Zed: {MARKER} party tonight",
        "01/02/2024, 10:01 - Yan: sure thing",
        f"02/02/2024, 11:00 - Zed: {MARKER} party again",
        f"03/02/2024, 12:00 - Yan: {MARKER} party is on",
        f"04/02/2024, 12:00 - Zed: {MARKER} party forever",
    ]
)


def occurrences(data_dir: Path) -> int:
    needle = MARKER.encode()
    return sum(p.read_bytes().count(needle) for p in data_dir.rglob("*") if p.is_file())


def _delete_one(client: TestClient, chat_id: str) -> None:
    assert client.delete(f"/api/chats/{chat_id}").status_code == 204


def _delete_all(client: TestClient, chat_id: str) -> None:
    assert client.delete("/api/me").status_code == 204


def _expire(client: TestClient, chat_id: str) -> None:
    with client.app.state.db.session_factory() as db:  # type: ignore[attr-defined]
        chat = db.get(Chat, chat_id)
        assert chat is not None
        chat.expires_at = utcnow() - timedelta(minutes=1)
        db.commit()
        assert purge_expired_chats(db) == 1


@pytest.mark.parametrize(
    "remove", [_delete_one, _delete_all, _expire], ids=["one", "all", "expiry"]
)
def test_deleted_content_is_gone_from_disk(
    make_settings, tmp_path: Path, remove: Callable[[TestClient, str], None]
) -> None:  # type: ignore[no-untyped-def]
    data_dir = tmp_path / "data"
    with TestClient(create_app(make_settings(data_dir=data_dir))) as client:
        chat_id = upload(client, data=EXPORT.encode(), filename="marker.txt").json()["id"]
        stats = client.get(f"/api/chats/{chat_id}/stats").json()
        assert any(MARKER in p["phrase"] for p in stats["recurring_phrases"])
        assert occurrences(data_dir) > 0  # the test can see the content before deletion
        remove(client, chat_id)
        assert occurrences(data_dir) == 0
