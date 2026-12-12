"""Exact analytics tests on a hand-built chat (every expected number is derivable by hand)."""

from __future__ import annotations

import time
from datetime import date, datetime, timedelta

from app.analytics.compute import compute_analytics
from app.analytics.emoji import extract_emoji
from app.analytics.models import AnalyticsMessage
from app.analytics.text import tokens, word_count


def msg(i: int, ts: str, p: str | None, text: str, kind: str = "text", edited: bool = False):  # type: ignore[no-untyped-def]
    return AnalyticsMessage(
        ordinal=i,
        sent_at=datetime.strptime(ts, "%Y-%m-%d %H:%M"),
        participant=p,
        kind=kind,
        text=text,
        is_edited=edited,
    )


CHAT = [
    msg(0, "2024-01-30 09:00", None, "Asha created group", "system"),
    msg(1, "2024-01-30 09:01", "p1", "chai break kab hai?"),  # starts conv 1
    msg(2, "2024-01-30 09:03", "p2", "chai break at 11 😂"),  # reply p2->p1, 2 min
    msg(3, "2024-01-30 09:04", "p2", "image omitted", "media"),
    msg(4, "2024-01-30 09:10", "p1", "ok see https://x.co 😂😂", edited=True),  # reply p1->p2, 6
    msg(5, "2024-01-31 22:00", "p3", "chai break tomorrow?"),  # new conv (gap), starts conv 2
    msg(6, "2024-01-31 22:30", "p1", "This message was deleted", "deleted"),  # reply p1->p3, 30
    msg(7, "2024-02-01 08:00", "p2", "❤️ chai break ❤"),  # new conv 3
    msg(8, "2024-02-01 08:20", "p1", "👍🏽"),  # reply p1->p2, 20
    msg(9, "2024-02-11 08:20", "p3", "back! 👨‍👩‍👧"),  # new conv 4, 10 day silence
]


def test_totals_and_participants() -> None:
    a = compute_analytics(CHAT, ["p1", "p2", "p3"])
    t = a.totals
    assert (t.messages, t.participant_messages) == (10, 9)
    assert t.kind_counts == {"deleted": 1, "media": 1, "system": 1, "text": 7}
    assert t.edited == 1
    assert (t.active_days, t.span_days, t.longest_daily_streak) == (4, 13, 3)
    assert t.conversations == 4
    assert t.messages_per_active_day == 2.2  # 9 / 4
    # words: "chai break kab hai"4 + "chai break at 11"4 + "ok see"2 + "chai break tomorrow"3
    #        + "chai break"2 + "" 0 + "back"1  (URLs and emoji are not words)
    assert t.words == 16

    p1, p2, p3 = a.participants
    assert (p1.messages, p2.messages, p3.messages) == (4, 3, 2)
    assert p1.share == round(4 / 9, 4)
    assert (p1.media, p2.media, p1.deleted, p1.edited, p1.links) == (0, 1, 1, 1, 1)
    assert (p1.questions, p3.questions) == (1, 1)
    assert p1.words == 6 and p1.avg_words == 2.0  # 3 text messages: 4 + 2 + 0
    assert (p1.emoji, p2.emoji, p3.emoji) == (3, 3, 1)
    assert (p1.conversations_started, p2.conversations_started, p3.conversations_started) == (
        1,
        1,
        2,
    )
    # p1 replied after 6, 30 and 20 minutes -> median 20; p2 replied once -> not enough data.
    assert (p1.replies, p1.median_reply_minutes) == (3, 20.0)
    assert (p2.replies, p2.median_reply_minutes) == (1, None)
    assert p1.busiest_hour == 9 and p1.active_days == 3


def test_time_series_and_conversations() -> None:
    a = compute_analytics(CHAT, ["p1", "p2", "p3"])
    assert [(m.month, m.total) for m in a.by_month] == [("2024-01", 6), ("2024-02", 3)]
    assert a.by_month[1].by_participant == {"p1": 1, "p2": 1, "p3": 1}
    assert a.by_day[0].day == date(2024, 1, 30) and a.by_day[0].count == 4
    assert a.busiest_day is not None and a.busiest_day.day == date(2024, 1, 30)
    assert sum(a.by_hour) == 9 and a.by_hour[9] == 4 and a.by_hour[22] == 2
    assert a.by_weekday[1] == 4  # 2024-01-30 was a Tuesday
    assert a.by_hour_participant["p3"][22] == 1
    lc = a.longest_conversation
    assert lc is not None and (lc.start_id, lc.end_id, lc.messages, lc.participants) == (
        "m1",
        "m4",
        4,
        2,
    )
    assert lc.duration_minutes == 9.0
    s = a.longest_silences[0]
    assert (s.before_id, s.after_id, s.days) == ("m8", "m9", 10.0)
    assert len(a.longest_silences) == 3
    assert [(r.replier, r.replied_to, r.count) for r in a.reply_pairs] == [
        ("p1", "p2", 2),
        ("p1", "p3", 1),
        ("p2", "p1", 1),
    ]


def test_emoji_and_phrases() -> None:
    a = compute_analytics(CHAT, ["p1", "p2", "p3"])
    assert [(e.emoji, e.count) for e in a.top_emoji][:2] == [("😂", 3), ("❤️", 2)]
    assert [e.emoji for e in a.emoji_by_participant["p3"]] == ["👨‍👩‍👧"]
    phrases = {p.phrase: p for p in a.recurring_phrases}
    chai = phrases["chai break"]
    assert (chai.messages, chai.distinct_days, chai.first_message_id) == (4, 3, "m1")
    assert (chai.top_participant, chai.top_share) == ("p2", 0.5)
    assert a.signature_phrases["p2"] == []  # 50% share is not a signature


def test_phrase_rules() -> None:
    day = datetime(2024, 3, 1, 10)
    rows = []
    for i in range(6):
        when = day + timedelta(days=i % 3, minutes=i)
        rows.append(
            AnalyticsMessage(
                ordinal=i,
                sent_at=when,
                participant="p1",
                kind="text",
                text="see you at the dhaba tonight",
            )
        )
    rows.append(
        AnalyticsMessage(
            ordinal=9, sent_at=day, participant="p2", kind="text", text="haha haha haha"
        )
    )
    a = compute_analytics(rows, ["p1", "p2"])
    names = [p.phrase for p in a.recurring_phrases]
    # Stopword-edged sub-phrases ("you at", "the dhaba") and same-count sub-phrases are dropped.
    # "see you" ends in a filler word and "at the dhaba" starts with one: both excluded.
    assert names == ["dhaba tonight"]
    assert "haha haha" not in names
    assert a.signature_phrases["p1"][0].top_share == 1.0

    once_a_day = [
        AnalyticsMessage(
            ordinal=i,
            sent_at=day + timedelta(minutes=i),
            participant="p1",
            kind="text",
            text="same day joke",
        )
        for i in range(5)
    ]
    assert compute_analytics(once_a_day, ["p1"]).recurring_phrases == []  # needs 2+ days


def test_empty_and_system_only_chats() -> None:
    empty = compute_analytics([], ["p1"])
    assert empty.totals.messages == 0 and empty.by_month == [] and empty.busiest_day is None
    system_only = compute_analytics([msg(0, "2024-01-01 10:00", None, "x", "system")], [])
    assert system_only.totals.participant_messages == 0 and system_only.participants == []


def test_text_helpers() -> None:
    assert tokens("कल मिलते हैं? https://x.y @Asha") == ["कल", "मिलते", "हैं"]
    assert word_count("don't stop — 11 baje") == 4
    assert extract_emoji("👍🏽 🇮🇳 1️⃣ © → ✔") == ["👍🏽", "🇮🇳", "1️⃣", "✔️"]
    assert extract_emoji("❤ ❤️") == ["❤️", "❤️"]


def test_large_chat_is_fast() -> None:
    start = datetime(2020, 1, 1)
    rows = [
        AnalyticsMessage(
            ordinal=i,
            sent_at=start + timedelta(minutes=7 * i),
            participant=f"p{i % 8 + 1}",
            kind="text",
            text=f"message number {i % 500} about the trip plan 😂",
        )
        for i in range(100_000)
    ]
    began = time.perf_counter()
    a = compute_analytics(rows, [f"p{i}" for i in range(1, 9)])
    assert a.totals.participant_messages == 100_000
    assert time.perf_counter() - began < 10


def test_question_means_a_sentence_ending_in_a_question_mark() -> None:
    from app.analytics.compute import is_question

    assert is_question("Friday chai at the usual stall? 5 pm")
    assert is_question("kal ka match dekha?? kya game tha")
    assert is_question("ready?")
    assert not is_question("see https://x.co/search?q=chai")
    assert not is_question("no questions here")
