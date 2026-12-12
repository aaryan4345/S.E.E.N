"""Chat upload, retrieval and deletion.

Upload contract: `POST /api/chats?consent=true` with the raw `.txt` file as the request body
(`Content-Type: text/plain`) and an optional `X-File-Name` header (URL-encoded). Using a raw body
instead of multipart means the file is read into memory with a hard size cap and never spooled to
a temporary file on disk.
"""

from __future__ import annotations

import logging
import time
from typing import Annotated
from urllib.parse import unquote

from fastapi import APIRouter, BackgroundTasks, Header, Query, Request, Response, status
from starlette.concurrency import run_in_threadpool

from app.api.deps import CurrentSession, DbDep, SettingsDep
from app.core.errors import AppError, ErrorCategory
from app.core.logging import log_fields
from app.parsing.models import ParseError
from app.parsing.parser import parse_export_bytes
from app.schemas.chats import ChatDetail, ChatList, MessagePage
from app.services import chats as chat_service
from app.services.analytics import precompute_analytics

router = APIRouter(prefix="/chats", tags=["chats"])
logger = logging.getLogger("app.chats")

_ALLOWED_EXTENSIONS = (".txt",)


async def _read_body_with_limit(request: Request, max_bytes: int) -> bytes:
    declared = request.headers.get("content-length")
    if declared is not None and declared.isdigit() and int(declared) > max_bytes:
        raise _too_large(max_bytes)
    chunks: list[bytes] = []
    received = 0
    async for chunk in request.stream():
        received += len(chunk)
        if received > max_bytes:
            raise _too_large(max_bytes)
        chunks.append(chunk)
    return b"".join(chunks)


def _too_large(max_bytes: int) -> AppError:
    return AppError(
        ErrorCategory.PAYLOAD_TOO_LARGE,
        f"The file is larger than the {max_bytes // (1024 * 1024)} MB limit.",
        status_code=413,
    )


@router.post("", response_model=ChatDetail, status_code=status.HTTP_201_CREATED)
async def upload_chat(
    request: Request,
    background: BackgroundTasks,
    current: CurrentSession,
    db: DbDep,
    settings: SettingsDep,
    consent: Annotated[bool, Query()] = False,
    x_file_name: Annotated[str | None, Header()] = None,
) -> ChatDetail:
    if not consent:
        raise AppError(
            ErrorCategory.CONSENT_REQUIRED,
            "Please confirm you have permission to analyse this conversation.",
            status_code=400,
        )
    filename = chat_service.sanitise_filename(unquote(x_file_name) if x_file_name else None)
    if filename is not None and not filename.lower().endswith(_ALLOWED_EXTENSIONS):
        raise AppError(
            ErrorCategory.UNSUPPORTED_FILE,
            "Please upload the WhatsApp export as a .txt file.",
            status_code=415,
        )

    started = time.perf_counter()
    data = await _read_body_with_limit(request, settings.max_upload_mb * 1024 * 1024)

    def parse_and_store() -> ChatDetail:
        try:
            parsed = parse_export_bytes(data)
        except ParseError as exc:
            logger.info("upload rejected", extra=log_fields(reason=exc.code.value, size=len(data)))
            raise AppError(ErrorCategory.UNSUPPORTED_FILE, exc.message, status_code=422) from exc
        chat = chat_service.create_chat(db, current, parsed, filename, settings.data_retention_days)
        logger.info(
            "chat uploaded",
            extra=log_fields(
                chat_id=chat.id,
                size=len(data),
                messages=chat.message_count,
                participants=len(parsed.participants),
                format=chat.source_format,
                warnings=[w.code for w in parsed.warnings],
                duration_ms=round((time.perf_counter() - started) * 1000, 1),
            ),
        )
        return chat_service.chat_detail(db, chat)

    detail = await run_in_threadpool(parse_and_store)
    # Statistics for large chats take a while; start them now so the Statistics tab is ready.
    background.add_task(precompute_analytics, request.app.state.db, detail.id)
    return detail


@router.get("", response_model=ChatList)
def list_chats(current: CurrentSession, db: DbDep) -> ChatList:
    return ChatList(items=chat_service.list_chats(db, current))


@router.get("/{chat_id}", response_model=ChatDetail)
def get_chat(chat_id: str, current: CurrentSession, db: DbDep) -> ChatDetail:
    return chat_service.chat_detail(db, chat_service.get_owned_chat(db, current, chat_id))


@router.get("/{chat_id}/messages", response_model=MessagePage)
def list_messages(
    chat_id: str,
    current: CurrentSession,
    db: DbDep,
    after: Annotated[int, Query(ge=-1)] = -1,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    participant: Annotated[str | None, Query(pattern=r"^p\d{1,6}$")] = None,
) -> MessagePage:
    chat = chat_service.get_owned_chat(db, current, chat_id)
    return chat_service.message_page(db, chat, after, limit, participant)


@router.delete("/{chat_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_chat(chat_id: str, request: Request, current: CurrentSession, db: DbDep) -> Response:
    chat = chat_service.get_owned_chat(db, current, chat_id)
    chat_service.delete_chat(db, chat, request.app.state.settings.data_dir)
    logger.info("chat deleted", extra=log_fields(chat_id=chat_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)
