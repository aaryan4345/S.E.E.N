"""WhatsApp `.txt` export parser.

Pipeline: lines → header detection (Android / iOS) → whole-file date-order resolution →
message assembly (multiline continuation) → sender / system / kind classification →
participant + stable ID assignment → chat-type detection.

Pure functions only: no I/O, no logging of content. Deterministic, so the same file always
yields the same message ordinals (`m0`, `m1`, …) and participant IDs (`p1`, `p2`, …).

Known limitation: a contact name that itself contains ": " is split at the first ": ".
"""

from __future__ import annotations

import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime

from app.parsing import patterns as P
from app.parsing.dates import build_datetime, resolve_date_order
from app.parsing.decoding import decode_export
from app.parsing.models import (
    ChatType,
    DateOrder,
    MessageKind,
    ParsedChat,
    ParsedMessage,
    ParsedParticipant,
    ParseError,
    ParseErrorCode,
    ParseWarning,
    SourceFormat,
)

_MAX_SENDER_LENGTH = 100
_HEADER_SEARCH_WINDOW = 50  # a WhatsApp header must appear within the first N non-empty lines


@dataclass(slots=True)
class _RawEntry:
    platform: str
    date: str
    time: str
    ampm: str | None
    rest: str
    raw_line: str
    continuation: list[str] = field(default_factory=list)

    def full_text(self) -> str:
        if not self.continuation:
            return self.rest
        return "\n".join([self.rest, *self.continuation])


def parse_export_bytes(data: bytes) -> ParsedChat:
    return parse_export_text(decode_export(data))


def parse_export_text(text: str) -> ParsedChat:
    warnings: list[ParseWarning] = []
    entries, preamble = _scan_lines(text)
    if not entries:
        raise ParseError(
            ParseErrorCode.NOT_WHATSAPP,
            "This doesn't look like a WhatsApp chat export. In WhatsApp, open the chat, choose "
            "Export chat → Without media, and upload the .txt file.",
        )
    if preamble:
        warnings.append(
            ParseWarning(
                "preamble_ignored",
                "Some lines at the start of the file were not part of any message and were "
                "skipped.",
                preamble,
            )
        )

    order, ambiguous = resolve_date_order([(e.date, e.time, e.ampm) for e in entries])
    if ambiguous:
        warnings.append(
            ParseWarning(
                "date_order_ambiguous",
                "Dates in this export could be day/month or month/day. Day/month was assumed.",
            )
        )

    messages, invalid_dates, system_speakers, long_senders = _assemble_messages(entries, order)
    if invalid_dates:
        warnings.append(
            ParseWarning(
                "invalid_timestamps",
                "Some lines looked like message headers but had impossible dates; they were kept "
                "as part of the previous message.",
                invalid_dates,
            )
        )
    if long_senders:
        warnings.append(
            ParseWarning(
                "unrecognised_lines",
                "Some lines could not be matched to a sender and were treated as notifications.",
                long_senders,
            )
        )

    participants = _assign_participants(messages)
    if not participants:
        raise ParseError(
            ParseErrorCode.NO_PARTICIPANT_MESSAGES,
            "This export contains no messages from people, only notifications.",
        )

    platform = Counter(e.platform for e in entries).most_common(1)[0][0]
    clock = "12h" if any(e.ampm for e in entries) else "24h"
    system_texts = [m.text for m in messages if m.kind is MessageKind.SYSTEM]
    non_participant_speakers = system_speakers - {p.key for p in participants}

    return ParsedChat(
        messages=messages,
        participants=participants,
        chat_type=_detect_chat_type(participants, system_texts, non_participant_speakers),
        source_format=SourceFormat(platform=platform, clock=clock, date_order=order),
        group_subject=_detect_subject(system_texts, non_participant_speakers),
        warnings=warnings,
    )


def normalise_name(name: str) -> str:
    cleaned = unicodedata.normalize("NFC", name).strip(P.INVISIBLE_PREFIX_CHARS + " \t")
    return " ".join(cleaned.split())


def _strip_invisible(text: str) -> str:
    return text.lstrip(P.INVISIBLE_PREFIX_CHARS)


def _scan_lines(text: str) -> tuple[list[_RawEntry], int]:
    entries: list[_RawEntry] = []
    preamble = 0
    non_empty_seen = 0
    for raw_line in text.split("\n"):
        line = _strip_invisible(raw_line)
        # Same length as `line`: single-character substitutions only, so match offsets map back.
        matchable = line.translate(P.SPACE_VARIANTS)
        match = P.IOS_HEADER.match(matchable)
        platform = "ios"
        if match is None:
            match = P.ANDROID_HEADER.match(matchable)
            platform = "android"
        if match is not None:
            entries.append(
                _RawEntry(
                    platform=platform,
                    date=match["date"],
                    time=match["time"],
                    ampm=match["ampm"],
                    rest=line[match.start("rest") :],
                    raw_line=raw_line,
                )
            )
            continue
        if entries:
            entries[-1].continuation.append(raw_line)
        elif line.strip():
            preamble += 1
            non_empty_seen += 1
            if non_empty_seen >= _HEADER_SEARCH_WINDOW:
                return [], preamble
    return entries, preamble


def _assemble_messages(
    entries: list[_RawEntry], order: DateOrder
) -> tuple[list[ParsedMessage], int, set[str], int]:
    messages: list[ParsedMessage] = []
    invalid_dates = 0
    long_senders = 0
    system_speakers: set[str] = set()
    valid_entries: list[tuple[_RawEntry, datetime]] = []

    for entry in entries:
        timestamp = build_datetime(entry.date, entry.time, entry.ampm, order)
        if timestamp is None:
            invalid_dates += 1
            if valid_entries:
                previous = valid_entries[-1][0]
                previous.continuation.append(entry.raw_line)
                previous.continuation.extend(entry.continuation)
            continue
        valid_entries.append((entry, timestamp))

    for ordinal, (entry, timestamp) in enumerate(valid_entries):
        sender, kind, body, edited, speaker, too_long = _classify(entry)
        if speaker:
            system_speakers.add(speaker)
        long_senders += too_long
        messages.append(
            ParsedMessage(
                ordinal=ordinal,
                timestamp=timestamp,
                sender_key=sender,
                kind=kind,
                text=body,
                is_edited=edited,
            )
        )
    return messages, invalid_dates, system_speakers, long_senders


def _classify(
    entry: _RawEntry,
) -> tuple[str | None, MessageKind, str, bool, str | None, int]:
    """Return (sender_key, kind, text, is_edited, system_speaker, too_long_flag)."""
    full = entry.full_text()
    rest_clean = _strip_invisible(entry.rest)

    if entry.platform == "android" and P.SYSTEM_WITH_COLON.match(rest_clean):
        return None, MessageKind.SYSTEM, _clean_text(full), False, None, 0

    split = P.SENDER_SPLIT.match(full)
    if split is None:
        return None, MessageKind.SYSTEM, _clean_text(full), False, None, 0

    sender_raw = split["sender"]
    content_raw = split["content"] or ""
    sender = normalise_name(sender_raw)
    if not sender or len(sender) > _MAX_SENDER_LENGTH:
        return None, MessageKind.SYSTEM, _clean_text(full), False, None, 1

    content = _strip_invisible(content_raw)
    marked = content_raw.startswith(P.INVISIBLE_PREFIX_CHARS[0])

    edited = False
    edited_match = P.EDITED_MARKER.search(content)
    if edited_match:
        edited = True
        content = content[: edited_match.start()]

    kind = _content_kind(content)
    captioned = P.CAPTIONED_MEDIA.search(content) if kind is MessageKind.TEXT else None
    if captioned:
        kind = MessageKind.MEDIA
        content = content[: captioned.start()] + captioned["placeholder"]
    # iOS writes notifications as "<group or contact name>: <LRM><event>".
    if (
        kind is MessageKind.TEXT
        and (marked or entry.platform == "ios")
        and P.SYSTEM_PHRASES.search(content.split("\n", 1)[0])
        and (marked or "end-to-end encrypted" in content)
    ):
        return None, MessageKind.SYSTEM, _clean_text(content), False, sender, 0

    return sender, kind, _clean_text(content), edited, None, 0


def _content_kind(content: str) -> MessageKind:
    stripped = content.strip()
    first_line = stripped.split("\n", 1)[0].strip()
    if P.DELETED.match(stripped):
        return MessageKind.DELETED
    if P.CONTACT.search(first_line):
        return MessageKind.CONTACT
    if P.MEDIA.match(first_line):
        return MessageKind.MEDIA
    if P.POLL.match(stripped):
        return MessageKind.POLL
    if P.LOCATION.match(stripped):
        return MessageKind.LOCATION
    if "\n" not in stripped and P.CALL.match(stripped):
        return MessageKind.CALL
    return MessageKind.TEXT


def _clean_text(text: str) -> str:
    # iOS also prefixes some continuation lines (e.g. poll options) with direction marks.
    return "\n".join(_strip_invisible(line) for line in text.split("\n")).rstrip()


def _assign_participants(messages: list[ParsedMessage]) -> list[ParsedParticipant]:
    by_key: dict[str, ParsedParticipant] = {}
    display_names: dict[str, str] = {}
    for message in messages:
        key = message.sender_key
        if key is None:
            continue
        participant = by_key.get(key)
        if participant is None:
            participant = ParsedParticipant(
                local_id=f"p{len(by_key) + 1}",
                key=key,
                display_name=display_names.setdefault(key, key),
                first_ordinal=message.ordinal,
            )
            by_key[key] = participant
        participant.message_count += 1
    return list(by_key.values())


def _detect_chat_type(
    participants: list[ParsedParticipant],
    system_texts: list[str],
    non_participant_speakers: set[str],
) -> ChatType:
    if len(participants) > 2 or non_participant_speakers:
        return ChatType.GROUP
    if any(P.GROUP_EVENT.search(text) for text in system_texts):
        return ChatType.GROUP
    return ChatType.DIRECT


def _detect_subject(system_texts: list[str], non_participant_speakers: set[str]) -> str | None:
    subject: str | None = None
    for text in system_texts:
        match = P.SUBJECT_CHANGED.search(text) or P.GROUP_CREATED.search(text)
        if match:
            subject = match["subject"]
    if subject is None and len(non_participant_speakers) == 1:
        subject = next(iter(non_participant_speakers))  # iOS: notifications come from the group
    return subject
