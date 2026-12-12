from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from urllib.parse import quote

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.db.models import BrowserSession, Chat, Message, Participant, utcnow
from app.main import create_app
from app.services.chats import purge_expired_chats

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "whatsapp"


def upload(
    client: TestClient,
    fixture: str = "android_24h_dmy_group.txt",
    *,
    consent: bool = True,
    filename: str | None = None,
    data: bytes | None = None,
):  # type: ignore[no-untyped-def]
    body = data if data is not None else (FIXTURES / fixture).read_bytes()
    headers = {"Content-Type": "text/plain"}
    name = filename if filename is not None else fixture
    if name:
        headers["X-File-Name"] = quote(name)
    return client.post(
        "/api/chats",
        params={"consent": "true" if consent else "false"},
        content=body,
        headers=headers,
    )


def count(client: TestClient, model) -> int:  # type: ignore[no-untyped-def]
    with client.app.state.db.session_factory() as db:  # type: ignore[attr-defined]
        return int(db.scalar(select(func.count()).select_from(model)) or 0)


def test_upload_parses_and_returns_detail(client: TestClient) -> None:
    response = upload(client)
    assert response.status_code == 201, response.text
    chat = response.json()
    assert chat["title"] == "Weekend Crew"
    assert chat["chat_type"] == "group"
    assert chat["source_format"] == "android_24h_dmy"
    assert chat["message_count"] == 10
    assert chat["participant_message_count"] == 6
    assert chat["participant_count"] == 3
    assert [p["id"] for p in chat["participants"]] == ["p1", "p2", "p3"]
    assert [p["display_name"] for p in chat["participants"]] == ["Riya Kapoor", "Dev", "Sam Wilson"]
    assert chat["kind_counts"] == {"system": 4, "text": 4, "media": 1, "deleted": 1}
    assert chat["first_message_at"] == "2024-03-14T21:00:00"
    assert chat["warnings"] == []


def test_title_from_filename_for_direct_chat(client: TestClient) -> None:
    response = upload(client, "direct_message.txt", filename="WhatsApp Chat with Tara.txt")
    assert response.json()["title"] == "Tara"
    response = upload(client, "direct_message.txt", filename="")
    assert response.json()["title"] == "Kabir & Tara"


def test_consent_is_required(client: TestClient) -> None:
    response = upload(client, consent=False)
    assert response.status_code == 400
    assert response.json()["error"]["category"] == "consent_required"
    assert count(client, Chat) == 0


def test_rejects_wrong_extension(client: TestClient) -> None:
    response = upload(client, filename="photo.jpg")
    assert response.status_code == 415
    assert response.json()["error"]["category"] == "unsupported_file"


def test_rejects_non_whatsapp_and_empty_without_echoing_content(client: TestClient) -> None:
    response = upload(client, "not_whatsapp.txt")
    assert response.status_code == 422
    assert response.json()["error"]["category"] == "unsupported_file"
    assert "Dear diary" not in response.text
    assert upload(client, "empty.txt").status_code == 422
    assert upload(client, data=b"PK\x03\x04zip", filename="chat.txt").status_code == 422
    assert count(client, Chat) == 0


def test_size_limit_enforced(make_settings) -> None:  # type: ignore[no-untyped-def]
    app = create_app(make_settings(max_upload_mb=1))
    with TestClient(app) as client:
        big = b"14/03/2024, 21:05 - A: " + b"x" * (1024 * 1024 + 10) + b"\n"
        response = upload(client, data=big, filename="big.txt")
    assert response.status_code == 413
    assert response.json()["error"]["category"] == "payload_too_large"


def test_messages_paging_and_participant_filter(client: TestClient) -> None:
    chat_id = upload(client).json()["id"]
    first = client.get(f"/api/chats/{chat_id}/messages", params={"limit": 4}).json()
    assert [m["id"] for m in first["items"]] == ["m0", "m1", "m2", "m3"]
    assert first["items"][0]["participant_id"] is None
    assert first["items"][0]["kind"] == "system"
    assert first["next_after"] == 3

    rest = client.get(
        f"/api/chats/{chat_id}/messages", params={"after": first["next_after"], "limit": 100}
    ).json()
    assert rest["items"][0]["id"] == "m4"
    assert rest["next_after"] is None
    multiline = rest["items"][0]
    assert multiline["participant_id"] == "p2"
    assert multiline["text"].count("\n") == 2

    dev = client.get(f"/api/chats/{chat_id}/messages", params={"participant": "p2"}).json()
    assert {m["participant_id"] for m in dev["items"]} == {"p2"}
    assert len(dev["items"]) == 2
    missing = client.get(f"/api/chats/{chat_id}/messages", params={"participant": "p99"})
    assert missing.status_code == 404


def test_list_chats(client: TestClient) -> None:
    upload(client)
    upload(client, "hindi_hinglish_emoji.txt")
    items = client.get("/api/chats").json()["items"]
    assert len(items) == 2
    assert items[0]["participant_count"] == 3


def test_sessions_cannot_see_each_others_chats(make_settings) -> None:  # type: ignore[no-untyped-def]
    app = create_app(make_settings())
    with TestClient(app) as alice, TestClient(app) as mallory:
        chat_id = upload(alice).json()["id"]
        mallory.get("/api/session")
        assert mallory.get(f"/api/chats/{chat_id}").status_code == 404
        assert mallory.get(f"/api/chats/{chat_id}/messages").status_code == 404
        assert mallory.delete(f"/api/chats/{chat_id}").status_code == 404
        assert mallory.get("/api/chats").json()["items"] == []
        assert alice.get(f"/api/chats/{chat_id}").status_code == 200


def test_delete_chat_cascades(client: TestClient) -> None:
    chat_id = upload(client).json()["id"]
    keep_id = upload(client, "direct_message.txt").json()["id"]
    assert client.delete(f"/api/chats/{chat_id}").status_code == 204
    assert client.get(f"/api/chats/{chat_id}").status_code == 404
    assert client.get(f"/api/chats/{keep_id}").status_code == 200
    assert count(client, Chat) == 1
    assert count(client, Participant) == 2
    assert count(client, Message) == 4


def test_delete_all_my_data(client: TestClient) -> None:
    upload(client)
    upload(client, "direct_message.txt")
    response = client.delete("/api/me")
    assert response.status_code == 204
    assert "cu_session=" in response.headers["set-cookie"]
    assert count(client, Chat) == 0
    assert count(client, Participant) == 0
    assert count(client, Message) == 0
    assert count(client, BrowserSession) == 0


def test_expired_chats_hidden_and_purged(client: TestClient) -> None:
    chat_id = upload(client).json()["id"]
    with client.app.state.db.session_factory() as db:  # type: ignore[attr-defined]
        chat = db.get(Chat, chat_id)
        assert chat is not None
        chat.expires_at = utcnow() - timedelta(minutes=1)
        db.commit()
    assert client.get(f"/api/chats/{chat_id}").status_code == 404
    assert client.get("/api/chats").json()["items"] == []
    with client.app.state.db.session_factory() as db:  # type: ignore[attr-defined]
        assert purge_expired_chats(db) == 1
    assert count(client, Message) == 0


def test_retention_window_from_settings(make_settings) -> None:  # type: ignore[no-untyped-def]
    app = create_app(make_settings(data_retention_days=3))
    with TestClient(app) as client:
        chat = upload(client).json()
    from datetime import datetime

    created = datetime.fromisoformat(chat["created_at"])
    expires = datetime.fromisoformat(chat["expires_at"])
    assert timedelta(days=3) - timedelta(seconds=5) < expires - created <= timedelta(days=3)


def test_upload_logs_contain_no_message_content(client: TestClient, caplog) -> None:  # type: ignore[no-untyped-def]
    import logging

    with caplog.at_level(logging.INFO):
        upload(client, "hindi_hinglish_emoji.txt")
        upload(client, "not_whatsapp.txt")
    rendered = " ".join(f"{r.getMessage()} {getattr(r, 'fields', '')}" for r in caplog.records)
    for private in ("अनन्या", "Rohit", "pakka", "Dear diary", "Vikram"):
        assert private not in rendered
    assert "chat uploaded" in rendered
