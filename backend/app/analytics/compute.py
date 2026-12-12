"""Compute ``ChatAnalytics`` from messages. Pure and deterministic: same input, same output.

Definitions (shown to users next to the numbers):
- A *conversation* starts at the first message or after a gap longer than
  ``CONVERSATION_GAP_MINUTES`` between participant messages.
- A *reply* is a participant message directly after someone else's message in the same
  conversation; its time is the gap between the two.
- *Recurring phrases* are 2-4 word sequences used in at least ``MIN_PHRASE_MESSAGES`` messages on
  at least two different days, not starting or ending with a filler word.
- Words, emoji and phrases come from text messages only (not media placeholders or notifications).
"""

from __future__ import annotations

import re
import statistics
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from datetime import date, datetime, timedelta
from functools import lru_cache

from app.analytics.emoji import extract_emoji
from app.analytics.models import (
    AnalyticsMessage,
    ChatAnalytics,
    DayCount,
    EmojiCount,
    MonthCount,
    ParticipantStats,
    Phrase,
    ReplyPair,
    Session,
    Silence,
    Totals,
)
from app.analytics.text import STOPWORDS, tokens, word_count

CONVERSATION_GAP_MINUTES = 60
MIN_REPLIES_FOR_MEDIAN = 3
MIN_PHRASE_MESSAGES = 3
PHRASE_SIZES = (2, 3, 4)
MAX_PHRASE_TOKENS_PER_MESSAGE = 80  # long pastes would dominate phrase counts
SIGNATURE_MIN_SHARE = 0.6
TOP_EMOJI = 15
TOP_EMOJI_PER_PERSON = 5
TOP_PHRASES = 20
TOP_SIGNATURES = 3
TOP_SILENCES = 5
TOP_REPLY_PAIRS = 20

_LINK_MARKERS = ("http://", "https://", "www.")
_URL = re.compile(r"(?:https?://|www\.)\S+", re.IGNORECASE)
_QUESTION = re.compile(r"\?+(?=\s|$)")


def is_question(text: str) -> bool:
    """A sentence in the message ends with "?" (anywhere, not only at the end; URLs ignored).

    "Friday chai at the usual stall? 5 pm" is a question; "https://x.co/?q=1" is not.
    """
    return _QUESTION.search(_URL.sub(" ", text)) is not None


def _mid(ordinal: int) -> str:
    return f"m{ordinal}"


def compute_analytics(
    messages: Sequence[AnalyticsMessage], participant_ids: Iterable[str]
) -> ChatAnalytics:
    """``messages`` must be in chat order; ``participant_ids`` lists every participant."""
    pids = list(participant_ids)
    # WhatsApp exports often repeat a small set of stock messages or short replies. Keep bounded
    # caches local to this calculation: this avoids repeated parsing without retaining chat text
    # across requests or after a chat is deleted.
    word_count_for = lru_cache(maxsize=2048)(word_count)
    question_for = lru_cache(maxsize=2048)(is_question)
    emoji_for = lru_cache(maxsize=2048)(lambda text: tuple(extract_emoji(text)))
    link_for = lru_cache(maxsize=2048)(lambda text: any(m in text.lower() for m in _LINK_MARKERS))
    spoken = [m for m in messages if m.participant is not None]
    texts = [m for m in spoken if m.kind == "text"]
    gap = timedelta(minutes=CONVERSATION_GAP_MINUTES)

    # --- conversations (sessions) and replies -------------------------------------------------
    sessions: list[list[AnalyticsMessage]] = []
    reply_gaps: dict[str, list[float]] = defaultdict(list)
    reply_pairs: Counter[tuple[str, str]] = Counter()
    started: Counter[str] = Counter()
    silences: list[Silence] = []
    previous: AnalyticsMessage | None = None
    for m in spoken:
        assert m.participant is not None
        if previous is None or m.sent_at - previous.sent_at > gap:
            sessions.append([m])
            started[m.participant] += 1
            if previous is not None:
                silences.append(
                    Silence(
                        before_id=_mid(previous.ordinal),
                        after_id=_mid(m.ordinal),
                        start_at=previous.sent_at,
                        end_at=m.sent_at,
                        days=round((m.sent_at - previous.sent_at).total_seconds() / 86400, 1),
                    )
                )
        else:
            sessions[-1].append(m)
            if previous.participant != m.participant and previous.participant is not None:
                minutes = max((m.sent_at - previous.sent_at).total_seconds(), 0) / 60
                reply_gaps[m.participant].append(minutes)
                reply_pairs[(m.participant, previous.participant)] += 1
        previous = m

    # --- per-participant counters -------------------------------------------------------------
    count: Counter[str] = Counter()
    words: Counter[str] = Counter()
    text_msgs: Counter[str] = Counter()
    media: Counter[str] = Counter()
    deleted: Counter[str] = Counter()
    edited: Counter[str] = Counter()
    questions: Counter[str] = Counter()
    links: Counter[str] = Counter()
    days_by: dict[str, set[date]] = defaultdict(set)
    first_at: dict[str, datetime] = {}
    last_at: dict[str, datetime] = {}
    hours_by: dict[str, list[int]] = {p: [0] * 24 for p in pids}
    emoji_by: dict[str, Counter[str]] = defaultdict(Counter)

    for m in spoken:
        p = m.participant
        assert p is not None
        count[p] += 1
        days_by[p].add(m.sent_at.date())
        first_at.setdefault(p, m.sent_at)
        last_at[p] = m.sent_at
        hours_by.setdefault(p, [0] * 24)[m.sent_at.hour] += 1
        if m.is_edited:
            edited[p] += 1
        if m.kind == "media":
            media[p] += 1
        elif m.kind == "deleted":
            deleted[p] += 1
        elif m.kind == "text":
            text_msgs[p] += 1
            words[p] += word_count_for(m.text)
            if question_for(m.text):
                questions[p] += 1
            if link_for(m.text):
                links[p] += 1
            emoji_by[p].update(emoji_for(m.text))

    total_spoken = len(spoken)
    participants = [
        ParticipantStats(
            id=p,
            messages=count[p],
            share=round(count[p] / total_spoken, 4) if total_spoken else 0.0,
            words=words[p],
            avg_words=round(words[p] / text_msgs[p], 1) if text_msgs[p] else 0.0,
            media=media[p],
            deleted=deleted[p],
            edited=edited[p],
            emoji=sum(emoji_by[p].values()),
            questions=questions[p],
            links=links[p],
            active_days=len(days_by[p]),
            first_message_at=first_at.get(p),
            last_message_at=last_at.get(p),
            busiest_hour=_argmax(hours_by[p]) if count[p] else None,
            conversations_started=started[p],
            replies=len(reply_gaps[p]),
            median_reply_minutes=(
                round(statistics.median(reply_gaps[p]), 1)
                if len(reply_gaps[p]) >= MIN_REPLIES_FOR_MEDIAN
                else None
            ),
        )
        for p in pids
    ]

    # --- time series --------------------------------------------------------------------------
    day_counts: Counter[date] = Counter(m.sent_at.date() for m in spoken)
    month_counts: dict[str, Counter[str]] = defaultdict(Counter)
    by_hour = [0] * 24
    by_weekday = [0] * 7
    for m in spoken:
        assert m.participant is not None
        month_counts[m.sent_at.strftime("%Y-%m")][m.participant] += 1
        by_hour[m.sent_at.hour] += 1
        by_weekday[m.sent_at.weekday()] += 1

    by_month = [
        MonthCount(
            month=month,
            total=sum(month_counts.get(month, Counter()).values()),
            by_participant={p: month_counts.get(month, Counter())[p] for p in pids},
        )
        for month in _month_range(spoken)
    ]
    by_day = [DayCount(day=d, count=c) for d, c in sorted(day_counts.items())]
    busiest_day = max(by_day, key=lambda d: (d.count, -d.day.toordinal())) if by_day else None

    longest = max(sessions, key=lambda s: (len(s), -s[0].ordinal)) if sessions else None
    longest_session = (
        Session(
            start_id=_mid(longest[0].ordinal),
            end_id=_mid(longest[-1].ordinal),
            start_at=longest[0].sent_at,
            messages=len(longest),
            participants=len({m.participant for m in longest}),
            duration_minutes=round(
                (longest[-1].sent_at - longest[0].sent_at).total_seconds() / 60, 1
            ),
        )
        if longest
        else None
    )

    all_emoji: Counter[str] = Counter()
    for counter in emoji_by.values():
        all_emoji.update(counter)

    phrases = _recurring_phrases(texts)

    first = messages[0].sent_at if messages else None
    last = max((m.sent_at for m in messages), default=None)
    totals = Totals(
        messages=len(messages),
        participant_messages=total_spoken,
        words=sum(words.values()),
        kind_counts=dict(sorted(Counter(m.kind for m in messages).items())),
        edited=sum(edited.values()),
        active_days=len(day_counts),
        span_days=((last.date() - first.date()).days + 1) if first and last else 0,
        first_at=first,
        last_at=last,
        messages_per_active_day=round(total_spoken / len(day_counts), 1) if day_counts else 0.0,
        longest_daily_streak=_longest_streak(day_counts.keys()),
        conversations=len(sessions),
    )

    return ChatAnalytics(
        conversation_gap_minutes=CONVERSATION_GAP_MINUTES,
        totals=totals,
        participants=participants,
        by_month=by_month,
        by_day=by_day,
        by_hour=by_hour,
        by_hour_participant=hours_by,
        by_weekday=by_weekday,
        busiest_day=busiest_day,
        longest_conversation=longest_session,
        longest_silences=sorted(silences, key=lambda s: (-s.days, s.start_at))[:TOP_SILENCES],
        reply_pairs=[
            ReplyPair(replier=a, replied_to=b, count=c)
            for (a, b), c in sorted(reply_pairs.items(), key=lambda kv: (-kv[1], kv[0]))[
                :TOP_REPLY_PAIRS
            ]
        ],
        top_emoji=_top_emoji(all_emoji, TOP_EMOJI),
        emoji_by_participant={p: _top_emoji(emoji_by[p], TOP_EMOJI_PER_PERSON) for p in pids},
        recurring_phrases=phrases[:TOP_PHRASES],
        signature_phrases=_signature_phrases(phrases, pids),
    )


# --- helpers ----------------------------------------------------------------------------------


def _argmax(values: list[int]) -> int:
    return max(range(len(values)), key=lambda i: (values[i], -i))


def _month_range(messages: Sequence[AnalyticsMessage]) -> list[str]:
    if not messages:
        return []
    start = min(m.sent_at for m in messages)
    end = max(m.sent_at for m in messages)
    months: list[str] = []
    year, month = start.year, start.month
    while (year, month) <= (end.year, end.month):
        months.append(f"{year:04d}-{month:02d}")
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return months


def _longest_streak(days: Iterable[date]) -> int:
    ordered = sorted(days)
    best = run = 0
    previous: date | None = None
    for d in ordered:
        run = run + 1 if previous is not None and (d - previous).days == 1 else 1
        best = max(best, run)
        previous = d
    return best


def _top_emoji(counter: Counter[str], limit: int) -> list[EmojiCount]:
    ranked = sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]
    return [EmojiCount(emoji=e, count=c) for e, c in ranked]


def _ngrams(words: list[str]) -> set[tuple[str, ...]]:
    found: set[tuple[str, ...]] = set()
    for n in PHRASE_SIZES:
        for i in range(len(words) - n + 1):
            gram = tuple(words[i : i + n])
            if gram[0] in STOPWORDS or gram[-1] in STOPWORDS:
                continue
            if len(set(gram)) == 1:  # "haha haha"
                continue
            found.add(gram)
    return found


def _recurring_phrases(texts: Sequence[AnalyticsMessage]) -> list[Phrase]:
    @lru_cache(maxsize=2048)
    def message_ngrams(text: str) -> frozenset[tuple[str, ...]]:
        words = tokens(text)
        if not words or len(words) > MAX_PHRASE_TOKENS_PER_MESSAGE:
            return frozenset()
        return frozenset(_ngrams(words))

    per_message: list[tuple[AnalyticsMessage, frozenset[tuple[str, ...]]]] = []
    counts: Counter[tuple[str, ...]] = Counter()
    for m in texts:
        grams = message_ngrams(m.text)
        if not grams:
            continue
        per_message.append((m, grams))
        counts.update(grams)

    candidates = {g for g, c in counts.items() if c >= MIN_PHRASE_MESSAGES}
    if not candidates:
        return []
    days: dict[tuple[str, ...], set[date]] = defaultdict(set)
    people: dict[tuple[str, ...], Counter[str]] = defaultdict(Counter)
    first: dict[tuple[str, ...], int] = {}
    for m, grams in per_message:
        for g in grams & candidates:
            days[g].add(m.sent_at.date())
            people[g][m.participant or ""] += 1
            first.setdefault(g, m.ordinal)

    kept = [g for g in candidates if len(days[g]) >= 2]
    # Drop a phrase when a longer phrase containing it occurs just as often ("see you" inside
    # "see you tomorrow" with the same count adds nothing).
    # Enumerating each longer phrase's own sub-phrases keeps this linear in the number of phrases
    # (comparing every pair was quadratic and took minutes on large chats).
    kept_set = set(kept)
    dominated: set[tuple[str, ...]] = set()
    for longer in kept:
        for size in range(1, len(longer)):
            for start in range(len(longer) - size + 1):
                shorter = longer[start : start + size]
                if shorter in kept_set and counts[shorter] == counts[longer]:
                    dominated.add(shorter)
    final = [g for g in kept if g not in dominated]
    final.sort(key=lambda g: (-counts[g], -len(g), " ".join(g)))
    result: list[Phrase] = []
    for g in final:
        top, top_count = sorted(people[g].items(), key=lambda kv: (-kv[1], kv[0]))[0]
        result.append(
            Phrase(
                phrase=" ".join(g),
                messages=counts[g],
                distinct_days=len(days[g]),
                top_participant=top,
                top_share=round(top_count / counts[g], 2),
                first_message_id=_mid(first[g]),
            )
        )
    return result


def _signature_phrases(phrases: list[Phrase], pids: list[str]) -> dict[str, list[Phrase]]:
    signatures: dict[str, list[Phrase]] = {p: [] for p in pids}
    for phrase in phrases:
        if phrase.top_share >= SIGNATURE_MIN_SHARE:
            bucket = signatures.setdefault(phrase.top_participant, [])
            if len(bucket) < TOP_SIGNATURES:
                bucket.append(phrase)
    return signatures
