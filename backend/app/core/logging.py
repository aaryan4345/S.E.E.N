"""Logging setup.

Policy: logs may contain request IDs, routes, status codes, timings, counts and error categories.
They must NEVER contain message text, participant names, file contents, cookies or secrets.
"""

from __future__ import annotations

import json
import logging
import sys
from contextvars import ContextVar
from datetime import UTC, datetime

request_id_var: ContextVar[str] = ContextVar("request_id", default="-")
_HANDLER_NAME = "chat-universe-json"


class _JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "request_id": getattr(record, "request_id", "-"),
            "msg": record.getMessage(),
        }
        extra = getattr(record, "fields", None)
        if isinstance(extra, dict):
            payload.update(extra)
        if record.exc_info and record.exc_info[0] is not None:
            # Only the exception type: messages can carry user data.
            payload["exc_type"] = record.exc_info[0].__name__
        return json.dumps(payload, ensure_ascii=False)


_base_record_factory = logging.getLogRecordFactory()


def _record_factory(*args: object, **kwargs: object) -> logging.LogRecord:
    # Capture the request ID when the record is created, not when it is formatted, so it stays
    # correct for deferred/queued handlers.
    record = _base_record_factory(*args, **kwargs)
    record.request_id = request_id_var.get()
    return record


def configure_logging(level: str) -> None:
    logging.setLogRecordFactory(_record_factory)
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(_JsonFormatter())
    handler.set_name(_HANDLER_NAME)
    root = logging.getLogger()
    # Replace only our own handler so repeated calls (tests, reloads) don't duplicate output and
    # handlers installed by other tools (e.g. pytest) are preserved.
    root.handlers = [h for h in root.handlers if h.get_name() != _HANDLER_NAME]
    root.addHandler(handler)
    root.setLevel(level.upper())
    # Uvicorn's access log duplicates our request log and includes query strings.
    logging.getLogger("uvicorn.access").disabled = True


def log_fields(**fields: object) -> dict[str, object]:
    """Helper for `logger.info("...", extra=log_fields(key=value))`."""
    return {"fields": fields}
