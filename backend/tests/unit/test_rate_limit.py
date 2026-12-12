"""Sliding-window limiter and request classification."""

from __future__ import annotations

from app.core.rate_limit import Limit, SlidingWindowLimiter, classify


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def test_limit_blocks_then_frees_after_window() -> None:
    clock = Clock()
    limiter = SlidingWindowLimiter(clock)
    limit = Limit("ai", 2, 60.0)
    assert limiter.hit([("k", limit)]) is None
    clock.now += 10
    assert limiter.hit([("k", limit)]) is None
    wait = limiter.hit([("k", limit)])
    assert wait == 50.0
    clock.now += 50
    assert limiter.hit([("k", limit)]) is None


def test_blocked_request_is_not_counted_under_any_key() -> None:
    limiter = SlidingWindowLimiter(Clock())
    small, big = Limit("ai", 1, 60.0), Limit("ai", 10, 60.0)
    assert limiter.hit([("a", small), ("b", big)]) is None
    assert limiter.hit([("a", small), ("b", big)]) is not None
    # "b" holds only the one successful event, so nine more fit under it alone.
    for _ in range(9):
        assert limiter.hit([("b", big)]) is None
    assert limiter.hit([("b", big)]) is not None


def test_eviction_bounds_memory() -> None:
    clock = Clock()
    limiter = SlidingWindowLimiter(clock, max_keys=10)
    limit = Limit("request", 5, 60.0)
    for i in range(50):
        clock.now += 1
        limiter.hit([(f"k{i}", limit)])
    assert len(limiter._events) <= 10


def test_classify() -> None:
    assert classify("POST", "/api/chats") == "upload"
    assert classify("GET", "/api/chats") is None
    for path in (
        "/api/chats/x/intelligence",
        "/api/chats/x/group",
        "/api/chats/x/pairs",
        "/api/chats/x/universe",
        "/api/chats/x/visuals",
        "/api/chats/x/wrapped",
        "/api/chats/x/ask",
        "/api/chats/x/people/p1/profile",
        "/api/chats/x/people/p1/roasts",
    ):
        assert classify("POST", path) == "ai", path
    assert classify("GET", "/api/chats/x/wrapped") is None
    assert classify("DELETE", "/api/chats/x") is None
