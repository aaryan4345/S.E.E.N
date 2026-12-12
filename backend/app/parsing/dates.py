"""Timestamp parsing and whole-file date-order (DMY / MDY / YMD) resolution."""

from __future__ import annotations

import re
from collections.abc import Sequence
from datetime import datetime

from app.parsing.models import DateOrder

_DATE_PARTS = re.compile(r"[./-]")


def split_date(raw: str) -> tuple[str, str, str]:
    a, b, c = _DATE_PARTS.split(raw)
    return a, b, c


def build_datetime(
    date_raw: str, time_raw: str, ampm: str | None, order: DateOrder
) -> datetime | None:
    """Return the timestamp, or None if the components are not a valid date/time."""
    a, b, c = split_date(date_raw)
    if order is DateOrder.YMD:
        year_s, month_s, day_s = a, b, c
    elif order is DateOrder.DMY:
        day_s, month_s, year_s = a, b, c
    else:
        month_s, day_s, year_s = a, b, c
    year = int(year_s)
    if len(year_s) <= 2:
        year += 2000

    time_parts = [int(p) for p in re.split(r"[:.]", time_raw)]
    hour, minute = time_parts[0], time_parts[1]
    second = time_parts[2] if len(time_parts) > 2 else 0
    if ampm:
        if not 1 <= hour <= 12:
            return None
        is_pm = ampm.strip().lower().startswith("p")
        hour = hour % 12 + (12 if is_pm else 0)
    try:
        return datetime(year, int(month_s), int(day_s), hour, minute, second)
    except ValueError:
        return None


def resolve_date_order(headers: Sequence[tuple[str, str, str | None]]) -> tuple[DateOrder, bool]:
    """Pick the date order for the whole file.

    `headers` holds (date, time, ampm) for every header line. Returns (order, is_ambiguous).
    Evidence first (a component > 12 can only be a day; a 4-digit first part means YMD); otherwise
    choose the order under which the messages are most chronological.
    """
    if not headers:
        return DateOrder.DMY, True
    first_parts = [split_date(d) for d, _, _ in headers]
    if all(len(p[0]) == 4 for p in first_parts):
        return DateOrder.YMD, False

    if all(int(p[0]) == int(p[1]) for p in first_parts):
        return DateOrder.DMY, False  # day == month everywhere: both orders give the same dates

    first_is_day = any(int(p[0]) > 12 for p in first_parts)
    second_is_day = any(int(p[1]) > 12 for p in first_parts)
    if first_is_day and not second_is_day:
        return DateOrder.DMY, False
    if second_is_day and not first_is_day:
        return DateOrder.MDY, False

    dmy_score = _chronology_score(headers, DateOrder.DMY)
    mdy_score = _chronology_score(headers, DateOrder.MDY)
    if mdy_score > dmy_score:
        return DateOrder.MDY, False
    if dmy_score > mdy_score:
        return DateOrder.DMY, False
    return DateOrder.DMY, True  # genuinely undecidable: DMY is the more common convention


def _chronology_score(headers: Sequence[tuple[str, str, str | None]], order: DateOrder) -> int:
    """Higher is better: invalid dates and backwards jumps count against an order."""
    score = 0
    previous: datetime | None = None
    for date_raw, time_raw, ampm in headers:
        current = build_datetime(date_raw, time_raw, ampm, order)
        if current is None:
            score -= 5
            continue
        if previous is not None and current < previous:
            score -= 1
        previous = current
    return score
