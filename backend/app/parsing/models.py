"""Plain data structures produced by the WhatsApp parser (no I/O, no database)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum

PARSER_VERSION = "whatsapp_txt_v1"


class MessageKind(StrEnum):
    TEXT = "text"
    MEDIA = "media"  # attachment placeholder (photo, video, audio, sticker, document, view-once…)
    DELETED = "deleted"
    POLL = "poll"
    LOCATION = "location"
    CONTACT = "contact"
    CALL = "call"
    SYSTEM = "system"  # group/system notification — never attributed to a participant


class ChatType(StrEnum):
    GROUP = "group"
    DIRECT = "direct"


class DateOrder(StrEnum):
    DMY = "dmy"
    MDY = "mdy"
    YMD = "ymd"


class ParseErrorCode(StrEnum):
    EMPTY = "empty_file"
    BINARY = "binary_file"
    ZIP = "zip_archive"
    ENCODING = "unsupported_encoding"
    NOT_WHATSAPP = "not_whatsapp_export"
    NO_PARTICIPANT_MESSAGES = "no_participant_messages"


class ParseError(Exception):
    """The input cannot be parsed. `message` is safe to show to users (contains no file content)."""

    def __init__(self, code: ParseErrorCode, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True, slots=True)
class ParseWarning:
    code: str
    message: str
    count: int = 1


@dataclass(slots=True)
class ParsedMessage:
    ordinal: int
    timestamp: datetime  # naive: the exporter's local time as written in the file
    sender_key: str | None  # normalised sender name; None for system messages
    kind: MessageKind
    text: str
    is_edited: bool = False

    @property
    def local_id(self) -> str:
        return f"m{self.ordinal}"


@dataclass(slots=True)
class ParsedParticipant:
    local_id: str  # "p1", "p2", … by order of first message
    key: str  # normalised name used to group messages
    display_name: str  # first-seen spelling as written in the export
    message_count: int = 0
    first_ordinal: int = 0


@dataclass(slots=True)
class SourceFormat:
    platform: str  # "android" | "ios"
    clock: str  # "24h" | "12h"
    date_order: DateOrder

    @property
    def label(self) -> str:
        return f"{self.platform}_{self.clock}_{self.date_order.value}"


@dataclass(slots=True)
class ParsedChat:
    messages: list[ParsedMessage]
    participants: list[ParsedParticipant]
    chat_type: ChatType
    source_format: SourceFormat
    group_subject: str | None
    warnings: list[ParseWarning] = field(default_factory=list)

    def participant_for(self, sender_key: str | None) -> ParsedParticipant | None:
        if sender_key is None:
            return None
        for participant in self.participants:
            if participant.key == sender_key:
                return participant
        return None
