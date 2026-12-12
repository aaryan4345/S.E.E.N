"""Private, path-checked storage for generated universe images."""

from __future__ import annotations

import os
import re
import uuid
from pathlib import Path

from app.core.errors import AppError, ErrorCategory

_UUID = re.compile(r"^[0-9a-f-]{36}$")
_STORAGE_KEY = re.compile(r"^[0-9a-f-]{36}\.(?:png|jpg|webp)$")
_EXTENSIONS = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp"}
MAX_IMAGE_BYTES = 15 * 1024 * 1024


def _root(data_dir: Path) -> Path:
    root = data_dir / "images"
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    return root.resolve()


def chat_image_dir(data_dir: Path, chat_id: str) -> Path:
    if not _UUID.fullmatch(chat_id):
        raise ValueError("Invalid chat ID.")
    root = _root(data_dir)
    directory = (root / chat_id).resolve()
    if directory.parent != root:
        raise ValueError("Image path escaped storage root.")
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    return directory


def image_path(data_dir: Path, chat_id: str, storage_key: str) -> Path:
    if not _STORAGE_KEY.fullmatch(storage_key):
        raise ValueError("Invalid image storage key.")
    directory = chat_image_dir(data_dir, chat_id)
    path = (directory / storage_key).resolve()
    if path.parent != directory:
        raise ValueError("Image path escaped chat directory.")
    return path


def validate_image(data: bytes, mime_type: str) -> str:
    if len(data) > MAX_IMAGE_BYTES:
        raise AppError(ErrorCategory.VALIDATION, "The generated image is too large.", 422)
    signatures = {
        "image/png": data.startswith(b"\x89PNG\r\n\x1a\n"),
        "image/jpeg": data.startswith(b"\xff\xd8\xff"),
        "image/webp": len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP",
    }
    if mime_type not in _EXTENSIONS or not signatures[mime_type]:
        raise AppError(ErrorCategory.VALIDATION, "The AI returned an unsupported image file.", 422)
    return mime_type


def save_image(data_dir: Path, chat_id: str, data: bytes, mime_type: str) -> tuple[str, Path]:
    validate_image(data, mime_type)
    storage_key = str(uuid.uuid4())
    destination = image_path(data_dir, chat_id, storage_key + _EXTENSIONS[mime_type])
    temporary = destination.with_suffix(destination.suffix + ".tmp")
    try:
        with temporary.open("xb") as stream:
            os.chmod(temporary, 0o600)
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, destination)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    return storage_key + _EXTENSIONS[mime_type], destination


def delete_chat_images(data_dir: Path, chat_id: str) -> None:
    if not _UUID.fullmatch(chat_id):
        return
    root = _root(data_dir)
    directory = root / chat_id
    if directory.is_symlink():
        directory.unlink(missing_ok=True)
    elif directory.is_dir():
        for child in directory.iterdir():
            if child.is_file() or child.is_symlink():
                child.unlink(missing_ok=True)
        directory.rmdir()
