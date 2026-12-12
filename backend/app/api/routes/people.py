"""People tab and individual profiles. Thin handlers; logic lives in services."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Body, Query, Request, Response, status

from app.api.deps import CurrentSession, DbDep
from app.pipeline.profile import ProfileSettings
from app.pipeline.profile_config import AnalysisConfig, Depth, Matching, RoastLevel, Tone
from app.schemas.profile import PeopleState, ProfileRequest, ProfileState
from app.services.chats import get_owned_chat
from app.services.profiles import people_state, profile_state, start_profile, start_roasts

router = APIRouter(tags=["people"])

_DEFAULT = AnalysisConfig()


def _settings(request: Request) -> ProfileSettings:
    return ProfileSettings.from_settings(request.app.state.settings)


def _ai(request: Request) -> bool:
    return request.app.state.ai_provider is not None


@router.get("/chats/{chat_id}/people", response_model=PeopleState)
def list_people(chat_id: str, request: Request, current: CurrentSession, db: DbDep) -> PeopleState:
    chat = get_owned_chat(db, current, chat_id)
    return people_state(db, chat, _settings(request), _ai(request))


@router.get("/chats/{chat_id}/people/{participant_id}", response_model=ProfileState)
def get_profile(
    chat_id: str,
    participant_id: str,
    request: Request,
    current: CurrentSession,
    db: DbDep,
    tone: Annotated[Tone, Query()] = _DEFAULT.tone,
    depth: Annotated[Depth, Query()] = _DEFAULT.depth,
    roast: Annotated[RoastLevel, Query()] = _DEFAULT.roast,
    character_matching: Annotated[Matching, Query()] = _DEFAULT.character_matching,
) -> ProfileState:
    chat = get_owned_chat(db, current, chat_id)
    config = AnalysisConfig(
        tone=tone, depth=depth, roast=roast, character_matching=character_matching
    )
    return profile_state(db, chat, participant_id, config, _settings(request), _ai(request))


@router.post("/chats/{chat_id}/people/{participant_id}/profile", response_model=ProfileState)
def post_profile(
    chat_id: str,
    participant_id: str,
    request: Request,
    response: Response,
    current: CurrentSession,
    db: DbDep,
    body: Annotated[ProfileRequest, Body()] = ProfileRequest(),  # noqa: B008
) -> ProfileState:
    chat = get_owned_chat(db, current, chat_id)
    state, created = start_profile(
        db, chat, participant_id, body.config, _settings(request), _ai(request)
    )
    if created:
        response.status_code = status.HTTP_202_ACCEPTED
        request.app.state.job_runner.wake()
    return state


@router.post("/chats/{chat_id}/people/{participant_id}/roasts", response_model=ProfileState)
def post_roasts(
    chat_id: str,
    participant_id: str,
    request: Request,
    response: Response,
    current: CurrentSession,
    db: DbDep,
    body: Annotated[ProfileRequest, Body()] = ProfileRequest(),  # noqa: B008
) -> ProfileState:
    chat = get_owned_chat(db, current, chat_id)
    state, created = start_roasts(
        db, chat, participant_id, body.config, _settings(request), _ai(request)
    )
    if created:
        response.status_code = status.HTTP_202_ACCEPTED
        request.app.state.job_runner.wake()
    return state
