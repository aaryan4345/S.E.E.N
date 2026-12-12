"""Regular expressions and phrase lists for WhatsApp exports.

System-event phrases cover WhatsApp's English UI. Exports from phones set to other UI languages
still parse (messages, senders, dates), but their system lines are detected only structurally
(a header line without a "Name: " part).
"""

from __future__ import annotations

import re

# Invisible marks WhatsApp inserts (LRM/RLM, BOM) and spaces used around am/pm.
INVISIBLE_PREFIX_CHARS = "\u200e\u200f\ufeff\u202a\u202b\u202c\u202d\u202e"
SPACE_VARIANTS = str.maketrans({"\u202f": " ", "\u00a0": " ", "\u2007": " "})

_DATE = r"(?P<date>\d{1,4}[./-]\d{1,2}[./-]\d{1,4})"
_TIME = r"(?P<time>\d{1,2}[:.]\d{2}(?:[:.]\d{2})?)"
_AMPM = r"(?:\s?(?P<ampm>[AaPp]\.?\s?[Mm]\.?))?"

# Android: "14/03/2024, 21:05 - Name: message"   (also without the comma)
ANDROID_HEADER = re.compile(rf"^{_DATE},?\s{_TIME}{_AMPM}\s[-\u2013]\s(?P<rest>.*)$")
# iOS: "[14/03/2024, 21:05:33] Name: message"
IOS_HEADER = re.compile(rf"^\[{_DATE},?\s{_TIME}{_AMPM}\]\s(?P<rest>.*)$")

SENDER_SPLIT = re.compile(r"^(?P<sender>[^\n]+?):(?:\s(?P<content>.*))?$", re.DOTALL)

# Android system lines that *contain* ": " and so would be mistaken for "Name: message".
SYSTEM_WITH_COLON = re.compile(
    r"^.{1,80}? (?:changed the subject (?:from|to) |created group |changed the group description"
    r"|changed this group's description)",
)

SYSTEM_PHRASES = re.compile(
    r"(?:end-to-end encrypted"
    r"|\bcreated (?:group|this group)\b"
    r"|\badded\b"
    r"|\bremoved\b"
    r"|\bleft$"
    r"|\bjoined using (?:this group's invite link|a group link|an invite link)"
    r"|\bjoined from the community\b"
    r"|\bchanged the subject\b"
    r"|\bchanged (?:this group's|the group) (?:icon|description|settings)"
    r"|\bdeleted (?:this group's icon|the group description)"
    r"|\bchanged their phone number\b"
    r"|\bchanged to \+?\d"
    r"|\bsecurity code\b.*\bchanged\b"
    r"|\b(?:now|no longer) an admin\b"
    r"|\bturned (?:on|off) disappearing messages\b"
    r"|\buses a default timer\b"
    r"|\bdisappearing messages\b"
    r"|\bpinned a message\b"
    r"|\brequested to join\b"
    r"|\bis a contact\b"
    r"|\bbusiness account\b"
    r"|\bchanged the group name\b"
    r"|\bWaiting for this message\b)",
    re.IGNORECASE,
)

# Events that only happen in group chats.
GROUP_EVENT = re.compile(
    r"(?:\bcreated (?:group|this group)\b|\badded\b|\bremoved\b|\bleft$|\bjoined using\b"
    r"|\bchanged the subject\b|\bchanged (?:this group's|the group) (?:icon|description|settings)"
    r"|\b(?:now|no longer) an admin\b|\bjoined from the community\b)",
    re.IGNORECASE,
)

SUBJECT_CHANGED = re.compile(r'changed the subject (?:from ".*" )?to "(?P<subject>.+)"')
GROUP_CREATED = re.compile(r'created group "(?P<subject>.+)"')

EDITED_MARKER = re.compile(r"\s*\u200e?<This message was edited>\s*$")

DELETED = re.compile(r"^(?:This message was deleted|You deleted this message)\.?$")
CONTACT = re.compile(r"(?:\.vcf \(file attached\)|^Contact card omitted)$", re.IGNORECASE)
MEDIA = re.compile(
    r"^(?:<Media omitted>"
    r"|(?:image|video|audio|sticker|GIF|document|voice message) omitted"
    r"|<attached: [^>]+>"
    r"|.+ \(file attached\)"
    r"|<View once message omitted>"
    r"|null)$",
    re.IGNORECASE,
)
# iOS appends the placeholder to a caption: "<caption> <LRM>image omitted".
CAPTIONED_MEDIA = re.compile(
    r"\u200e(?P<placeholder>(?:image|video|audio|sticker|GIF|document) omitted)$",
    re.IGNORECASE,
)
POLL = re.compile(r"^POLL:")
LOCATION = re.compile(r"^(?:location: https?://\S+|Live location shared)$", re.IGNORECASE)
CALL = re.compile(
    r"^(?:Missed (?:group )?(?:voice|video) call|(?:Voice|Video) call)\b", re.IGNORECASE
)

FILENAME_TITLE = re.compile(
    r"^WhatsApp Chat (?:with|-) (?P<title>.+?)(?: \(\d+\))?$", re.IGNORECASE
)
