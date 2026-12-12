from __future__ import annotations

import uuid

import pytest

from app.core.errors import AppError
from app.services.image_storage import delete_chat_images, image_path, save_image, validate_image

_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
)


def test_image_storage_validates_mime_magic_and_chat_scoped_paths(tmp_path) -> None:  # type: ignore[no-untyped-def]
    chat_id = str(uuid.uuid4())
    (mime_type,) = ("image/png",)
    assert validate_image(_PNG, mime_type) == mime_type
    key, path = save_image(tmp_path, chat_id, _PNG, mime_type)
    assert path.read_bytes() == _PNG
    assert path.stat().st_mode & 0o777 == 0o600
    assert image_path(tmp_path, chat_id, key) == path
    with pytest.raises(ValueError):
        image_path(tmp_path, chat_id, "../escape.png")
    delete_chat_images(tmp_path, chat_id)
    assert not path.exists()


def test_image_storage_rejects_mime_spoofing() -> None:
    with pytest.raises(AppError, match="unsupported image"):
        validate_image(b"not an image", "image/png")
