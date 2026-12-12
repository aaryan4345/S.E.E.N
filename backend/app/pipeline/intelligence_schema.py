"""Stage 1 output: conversation intelligence. Every item cites message IDs from the chat.

Quotes are never generated: evidence text is always re-read from the database by message ID.
"""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

from app.ai.language import Verbatim

INTELLIGENCE_SCHEMA_VERSION = "intelligence_schema_v1"

MessageId = Annotated[str, Field(pattern=r"^m\d+$")]
ParticipantId = Annotated[str, Field(pattern=r"^p\d+$")]


def keep_first(limit: int) -> BeforeValidator:
    """Citation lists: drop repeats and keep the first ``limit`` IDs instead of rejecting the
    whole answer when the model over-cites. Every kept ID is still checked against the database
    (and by the evidence review); nothing is added or invented."""

    def trim(value: object) -> object:
        if isinstance(value, list):
            return list(dict.fromkeys(value))[:limit]
        return value

    return BeforeValidator(trim)


Ids = Annotated[list[MessageId], Field(min_length=1, max_length=12), keep_first(12)]
Text = Annotated[str, Field(min_length=1, max_length=600)]
Label = Annotated[str, Field(min_length=1, max_length=80)]


class _Item(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Topic(_Item):
    label: Label
    description: Text
    message_ids: Ids


class Incident(_Item):
    title: Label
    description: Text
    message_ids: Ids


class RunningJoke(_Item):
    title: Label
    description: Text = Field(description="What the joke is and why it keeps coming back")
    origin_message_id: MessageId = Field(description="Earliest message where the joke appears")
    message_ids: Ids


class Reference(_Item):
    name: Annotated[str, Verbatim, Field(min_length=1, max_length=80)] = Field(
        description="The reference as the group writes it (a place, show, meme, person, thing)"
    )
    description: Text
    message_ids: Ids


class Nickname(_Item):
    nickname: Annotated[str, Verbatim, Field(min_length=1, max_length=60)]
    participant_id: ParticipantId | None = Field(
        description="Participant the nickname refers to, or null if it is someone outside the chat"
    )
    description: Text
    message_ids: Ids


class Tradition(_Item):
    title: Label
    description: Text
    message_ids: Ids


class InteractionPattern(_Item):
    description: Text
    participant_ids: Annotated[list[ParticipantId], Field(min_length=1, max_length=12)]
    message_ids: Ids


class Period(_Item):
    label: Label
    description: Text
    start_message_id: MessageId
    end_message_id: MessageId


class ConversationIntelligence(_Item):
    overview: Annotated[str, Field(min_length=1, max_length=1200)]
    topics: Annotated[list[Topic], Field(max_length=12)]
    incidents: Annotated[list[Incident], Field(max_length=12)]
    running_jokes: Annotated[list[RunningJoke], Field(max_length=12)]
    references: Annotated[list[Reference], Field(max_length=12)]
    nicknames: Annotated[list[Nickname], Field(max_length=15)]
    traditions: Annotated[list[Tradition], Field(max_length=8)]
    interaction_patterns: Annotated[list[InteractionPattern], Field(max_length=10)]
    periods: Annotated[list[Period], Field(max_length=8)]
    uncertainties: Annotated[list[Annotated[str, Field(max_length=300)]], Field(max_length=6)]


def cited_message_ids(result: ConversationIntelligence) -> list[str]:
    ids: list[str] = []
    for group in (
        result.topics,
        result.incidents,
        result.running_jokes,
        result.references,
        result.nicknames,
        result.traditions,
        result.interaction_patterns,
    ):
        for item in group:
            ids += item.message_ids
    ids += [j.origin_message_id for j in result.running_jokes]
    for p in result.periods:
        ids += [p.start_message_id, p.end_message_id]
    return ids


def cited_participant_ids(result: ConversationIntelligence) -> list[str]:
    ids = [n.participant_id for n in result.nicknames if n.participant_id is not None]
    for pattern in result.interaction_patterns:
        ids += pattern.participant_ids
    return ids
