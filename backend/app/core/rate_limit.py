"""In-memory sliding-window rate limiting (pure ASGI, never reads request bodies).

Limits are counted per browser session (cookie, hashed) **and** per client IP, so clearing cookies
does not reset them. Three classes of request are limited:

- ``upload``: ``POST /api/chats`` (parsing is CPU and memory heavy).
- ``ai``: POSTs that can start Gemini work (jobs and Ask AI) — contains free-tier quota and cost.
- ``request``: every ``/api`` request, per IP only, as a coarse flood guard.

State is per process: with several workers each one enforces its own limits (documented in
``docs/DEPLOYMENT.md``).

Client IPs come from the socket unless ``trusted_proxy_hops`` is set. Each trusted proxy appends
the address it saw to ``X-Forwarded-For``, so the client is the entry ``hops`` places from the
right; anything further left was sent by the client and is ignored. (The Next.js server only sets
the header when it is absent, so it is not a trusted hop: count the edge proxies in front of it.)
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import re
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass

from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.errors import ErrorCategory
from app.core.logging import log_fields, request_id_var

logger = logging.getLogger("app.rate_limit")

_AI_PATH = re.compile(
    r"^/api/chats/[^/]+/(intelligence|group|pairs|universe|visuals|wrapped|ask"
    r"|people/[^/]+/(profile|roasts))$"
)


@dataclass(frozen=True)
class Limit:
    name: str
    max_events: int
    window_s: float


@dataclass(frozen=True)
class RateLimitConfig:
    uploads_per_hour: int
    ai_requests_per_hour: int
    requests_per_minute: int
    ip_multiplier: int
    trusted_proxy_hops: int
    cookie_name: str


class SlidingWindowLimiter:
    """Thread-safe event log per key; ``hit`` records an event only if it is within the limit."""

    def __init__(self, clock: Callable[[], float] = time.monotonic, max_keys: int = 50_000) -> None:
        self._clock = clock
        self._events: dict[str, deque[float]] = {}
        self._lock = threading.Lock()
        self._max_keys = max_keys

    def hit(self, keys: list[tuple[str, Limit]]) -> float | None:
        """Record one event under every key, or none if any key is full.

        Returns ``None`` when allowed, else the seconds until the earliest full key frees a slot.
        """
        now = self._clock()
        with self._lock:
            wait = 0.0
            for key, limit in keys:
                log = self._trim(key, limit, now)
                if len(log) >= limit.max_events:
                    wait = max(wait, log[0] + limit.window_s - now)
            if wait > 0:
                return wait
            for key, _ in keys:
                self._events.setdefault(key, deque()).append(now)
            if len(self._events) > self._max_keys:
                self._evict(now)
            return None

    def _trim(self, key: str, limit: Limit, now: float) -> deque[float]:
        log = self._events.get(key)
        if log is None:
            return deque()
        while log and log[0] <= now - limit.window_s:
            log.popleft()
        return log

    def _evict(self, now: float) -> None:
        # Drop keys idle for over an hour (the longest window), then the oldest if still too many.
        stale = [k for k, log in self._events.items() if not log or log[-1] <= now - 3600]
        for key in stale:
            del self._events[key]
        if len(self._events) > self._max_keys:
            by_age = sorted(self._events, key=lambda k: self._events[k][-1])
            for key in by_age[: len(self._events) - self._max_keys]:
                del self._events[key]


def classify(method: str, path: str) -> str | None:
    if method != "POST":
        return None
    if path == "/api/chats":
        return "upload"
    if _AI_PATH.match(path):
        return "ai"
    return None


class RateLimitMiddleware:
    def __init__(
        self,
        app: ASGIApp,
        config: RateLimitConfig,
        limiter: SlidingWindowLimiter | None = None,
    ) -> None:
        self.app = app
        self.config = config
        self.limiter = limiter or SlidingWindowLimiter()

    def _client_ip(self, scope: Scope, headers: dict[bytes, bytes]) -> str:
        hops = self.config.trusted_proxy_hops
        if hops > 0:
            forwarded = headers.get(b"x-forwarded-for", b"").decode("latin-1")
            entries = [e.strip() for e in forwarded.split(",") if e.strip()]
            if len(entries) >= hops:
                return entries[-hops]
        client = scope.get("client")
        return str(client[0]) if client else "unknown"

    def _session_key(self, headers: dict[bytes, bytes]) -> str | None:
        raw = headers.get(b"cookie", b"").decode("latin-1")
        prefix = f"{self.config.cookie_name}="
        for part in raw.split(";"):
            part = part.strip()
            if part.startswith(prefix) and len(part) > len(prefix):
                return hashlib.sha256(part[len(prefix) :].encode()).hexdigest()[:32]
        return None

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        path = scope.get("path", "") if scope["type"] == "http" else ""
        if not path.startswith("/api/") or path == "/api/health":
            await self.app(scope, receive, send)
            return
        headers = dict(scope.get("headers", []))
        ip = self._client_ip(scope, headers)
        cfg = self.config
        keys: list[tuple[str, Limit]] = [
            (f"ip:req:{ip}", Limit("request", cfg.requests_per_minute, 60.0))
        ]
        kind = classify(scope.get("method", ""), path)
        if kind is not None:
            per_hour = cfg.uploads_per_hour if kind == "upload" else cfg.ai_requests_per_hour
            limit = Limit(kind, per_hour, 3600.0)
            keys.append((f"ip:{kind}:{ip}", Limit(kind, per_hour * cfg.ip_multiplier, 3600.0)))
            session = self._session_key(headers)
            if session is not None:
                keys.append((f"s:{kind}:{session}", limit))
        wait = self.limiter.hit(keys)
        if wait is None:
            await self.app(scope, receive, send)
            return
        retry_after = max(1, math.ceil(wait))
        logger.info(
            "rate limited", extra=log_fields(kind=kind or "request", retry_after_s=retry_after)
        )
        await _send_limited(send, kind or "request", retry_after)


_MESSAGES = {
    "upload": "You've uploaded a lot of chats recently.",
    "ai": "You've started a lot of AI analyses recently.",
    "request": "Too many requests.",
}


async def _send_limited(send: Send, kind: str, retry_after: int) -> None:
    minutes = math.ceil(retry_after / 60)
    when = f"{retry_after} seconds" if retry_after < 120 else f"{minutes} minutes"
    body = json.dumps(
        {
            "error": {
                "category": ErrorCategory.RATE_LIMITED.value,
                "message": f"{_MESSAGES[kind]} Please try again in about {when}.",
                "request_id": request_id_var.get(),
                "details": {"retry_after_s": retry_after, "limit": kind},
            }
        }
    ).encode()
    await send(
        {
            "type": "http.response.start",
            "status": 429,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode()),
                (b"retry-after", str(retry_after).encode()),
            ],
        }
    )
    await send({"type": "http.response.body", "body": body})
