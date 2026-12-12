"""People tab and individual profiles: reading state and starting jobs (Phase 5)."""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.analytics.models import ChatAnalytics
from app.catalog import load_catalog
from app.core.errors import AppError, ErrorCategory
from app.db.models import Artifact, Chat, Job, Message, Participant
from app.jobs.runner import ACTIVE_STATUSES, QUEUED
from app.pipeline import intelligence
from app.pipeline.profile import (
    MAP_REQUIRED,
    PROFILE_JOB,
    ROASTS_JOB,
    ROASTS_KIND,
    ProfileSettings,
    insufficient_message,
    matches_key,
    observations_key,
    profile_key,
)
from app.pipeline.profile_checks import MIN_TEXT_MESSAGES
from app.pipeline.profile_config import AnalysisConfig, roasts_prefix
from app.pipeline.profile_schema import PROFILE_SCHEMA_VERSION, PersonalityProfile
from app.pipeline.stat_text import fill, stat_values
from app.prompts.registry import load_prompt
from app.schemas.analysis import EvidenceMessage
from app.schemas.profile import (
    MatchOut,
    PeopleState,
    PersonSummary,
    ProfileState,
    RoastsOut,
    Status,
    VerifiedObservation,
)
from app.services.analysis import AI_CONSENT_REQUIRED, job_out
from app.services.analytics import get_or_compute_analytics
from app.services.artifacts import find_artifact
from app.services.chat_data import messages_by_ids

_JOB_KINDS = (PROFILE_JOB, ROASTS_JOB)


def _map_ready(session: Session, chat: Chat, s: ProfileSettings) -> bool:
    config = intelligence.IntelligenceConfig(s.model, s.max_chunk_tokens, s.overlap_messages)
    return find_artifact(session, chat.id, intelligence.final_key(config)) is not None


def _participants(session: Session, chat_id: str) -> list[Participant]:
    return list(
        session.scalars(
            select(Participant)
            .where(Participant.chat_id == chat_id)
            .order_by(Participant.message_count.desc(), Participant.first_message_ordinal)
        )
    )


def _text_counts(session: Session, chat_id: str) -> dict[str, int]:
    rows = session.execute(
        select(Message.participant_id, func.count())
        .where(Message.chat_id == chat_id, Message.kind == "text")
        .group_by(Message.participant_id)
    ).all()
    return {pk: n for pk, n in rows if pk is not None}


def _latest_jobs(session: Session, chat_id: str) -> dict[str, Job]:
    """Newest profile/roast job per participant ID."""
    jobs = session.scalars(
        select(Job)
        .where(Job.chat_id == chat_id, Job.kind.in_(_JOB_KINDS))
        .order_by(Job.created_at.desc())
    )
    latest: dict[str, Job] = {}
    for job in jobs:
        pid = str(job.params.get("participant_id", ""))
        latest.setdefault(pid, job)
    return latest


def _status(job: Job | None, ready: bool) -> Status:
    if job is not None and job.status in ACTIVE_STATUSES:
        return "queued" if job.status == QUEUED else "running"
    if ready:
        return "ready"
    if job is not None and job.status == "failed":
        return "failed"
    return "not_started"


def people_state(
    session: Session, chat: Chat, s: ProfileSettings, ai_available: bool
) -> PeopleState:
    counts = _text_counts(session, chat.id)
    jobs = _latest_jobs(session, chat.id)
    people = []
    for p in _participants(session, chat.id):
        text = counts.get(p.id, 0)
        ready = (
            find_artifact(session, chat.id, profile_key(s, p.local_id, AnalysisConfig()))
            is not None
        )
        job = jobs.get(p.local_id)
        people.append(
            PersonSummary(
                id=p.local_id,
                display_name=p.display_name,
                message_count=p.message_count,
                text_messages=text,
                eligible=text >= MIN_TEXT_MESSAGES,
                status=_status(job, ready),
                job=job_out(job) if job else None,
            )
        )
    return PeopleState(
        map_ready=_map_ready(session, chat, s),
        ai_available=ai_available,
        ai_consent_at=chat.ai_consent_at,
        min_text_messages=MIN_TEXT_MESSAGES,
        people=people,
    )


def _participant(session: Session, chat: Chat, pid: str) -> Participant:
    found = session.scalar(
        select(Participant).where(Participant.chat_id == chat.id, Participant.local_id == pid)
    )
    if found is None:
        raise AppError(ErrorCategory.NOT_FOUND, "This person isn't in the chat.", status_code=404)
    return found


def latest_roasts(
    session: Session, chat_id: str, s: ProfileSettings, pid: str, config: AnalysisConfig
) -> Artifact | None:
    return session.scalar(
        select(Artifact)
        .where(
            Artifact.chat_id == chat_id,
            Artifact.kind == ROASTS_KIND,
            Artifact.subject == pid,
            Artifact.prompt_version == _roasts_version(),
            Artifact.schema_version == PROFILE_SCHEMA_VERSION,
            Artifact.model_id == s.model,
            Artifact.config_hash.startswith(roasts_prefix(config), autoescape=True),
        )
        .order_by(Artifact.created_at.desc())
        .limit(1)
    )


def _roasts_version() -> str:
    roasts, qa = load_prompt("roasts"), load_prompt("claim_qa")
    return f"{roasts.name}_v{roasts.version}+{qa.name}_v{qa.version}"


def _evidence(session: Session, chat: Chat, ids: set[str]) -> dict[str, EvidenceMessage]:
    local_by_pk = {p.id: p.local_id for p in _participants(session, chat.id)}
    return {
        f"m{m.ordinal}": EvidenceMessage(
            id=f"m{m.ordinal}",
            participant_id=local_by_pk.get(m.participant_id) if m.participant_id else None,
            sent_at=m.sent_at,
            kind=m.kind,
            text=m.text,
        )
        for m in messages_by_ids(session, chat.id, ids)
    }


def profile_state(
    session: Session,
    chat: Chat,
    pid: str,
    config: AnalysisConfig,
    s: ProfileSettings,
    ai_available: bool,
) -> ProfileState:
    person = _participant(session, chat, pid)
    text = _text_counts(session, chat.id).get(person.id, 0)
    eligible = text >= MIN_TEXT_MESSAGES
    reason: str | None = None
    if not eligible:
        reason = insufficient_message(person.display_name)
    elif not ai_available:
        reason = "AI analysis isn't set up on this server."
    elif not _map_ready(session, chat, s):
        reason = MAP_REQUIRED

    analytics: ChatAnalytics = get_or_compute_analytics(session, chat)
    measured = next((p for p in analytics.participants if p.id == pid), None)

    obs_row = find_artifact(session, chat.id, observations_key(s, pid))
    profile_row = find_artifact(session, chat.id, profile_key(s, pid, config))
    matches_row = find_artifact(session, chat.id, matches_key(s, pid, config))
    roasts_row = latest_roasts(session, chat.id, s, pid, config)

    observations = None
    ids: set[str] = set()
    dropped: dict[str, int] = {}
    adjustments = 0
    if obs_row is not None:
        obs_data: dict[str, Any] = obs_row.data
        observations = [VerifiedObservation.model_validate(o) for o in obs_data["observations"]]
        ids = {m for o in observations for m in o.message_ids}
        dropped = dict(obs_data.get("dropped", {}))
        adjustments = len(obs_data.get("adjustments", []))

    matches = None
    if matches_row is not None:
        characters = load_catalog().by_id()
        match_data: dict[str, Any] = matches_row.data
        matches = [
            MatchOut.model_validate({**m, "character": characters[m["character_id"]]})
            for m in match_data["result"]["matches"]
            if m["character_id"] in characters
        ]

    roasts = None
    if roasts_row is not None:
        data: dict[str, Any] = roasts_row.data
        roasts = RoastsOut(items=data["roasts"], variant=data["variant"], dropped=data["dropped"])

    profile = None
    if profile_row is not None:
        profile_data: dict[str, Any] = profile_row.data
        values = stat_values(analytics, pid)
        profile = PersonalityProfile.model_validate(fill(profile_data["profile"], values))

    job = _latest_jobs(session, chat.id).get(pid)
    complete = profile_row is not None and matches_row is not None and roasts_row is not None
    return ProfileState(
        participant_id=pid,
        display_name=person.display_name,
        eligible=eligible,
        unavailable_reason=reason,
        status=_status(job, complete),
        job=job_out(job) if job else None,
        config=config,
        measured=measured,
        observations=observations,
        observations_dropped=dropped,
        frequency_adjustments=adjustments,
        profile=profile,
        matches=matches,
        roasts=roasts,
        evidence=_evidence(session, chat, ids) if ids else {},
    )


def _guard(session: Session, chat: Chat, pid: str, s: ProfileSettings, ai_available: bool) -> None:
    person = _participant(session, chat, pid)
    if not ai_available:
        raise AppError(
            ErrorCategory.AI_UNAVAILABLE, "AI analysis isn't set up on this server yet.", 503
        )
    if chat.ai_consent_at is None:
        raise AppError(ErrorCategory.CONSENT_REQUIRED, AI_CONSENT_REQUIRED, status_code=400)
    if _text_counts(session, chat.id).get(person.id, 0) < MIN_TEXT_MESSAGES:
        raise AppError(
            ErrorCategory.INSUFFICIENT_DATA, insufficient_message(person.display_name), 422
        )
    if not _map_ready(session, chat, s):
        raise AppError(ErrorCategory.MAP_REQUIRED, MAP_REQUIRED, status_code=409)


def _active_job(session: Session, chat: Chat, pid: str) -> Job | None:
    job = _latest_jobs(session, chat.id).get(pid)
    return job if job is not None and job.status in ACTIVE_STATUSES else None


def start_profile(
    session: Session,
    chat: Chat,
    pid: str,
    config: AnalysisConfig,
    s: ProfileSettings,
    ai_available: bool,
) -> tuple[ProfileState, bool]:
    """Queue a profile job unless everything for this config is cached or a job is active."""
    _guard(session, chat, pid, s, ai_available)
    state = profile_state(session, chat, pid, config, s, ai_available)
    if state.status in ("ready", "queued", "running"):
        return state, False
    params = {"participant_id": pid, "config": config.model_dump()}
    session.add(Job(chat_id=chat.id, kind=PROFILE_JOB, status=QUEUED, params=params))
    session.commit()
    return profile_state(session, chat, pid, config, s, ai_available), True


def start_roasts(
    session: Session,
    chat: Chat,
    pid: str,
    config: AnalysisConfig,
    s: ProfileSettings,
    ai_available: bool,
) -> tuple[ProfileState, bool]:
    """Queue a fresh set of roasts (new variant), reusing the observations and profile."""
    _guard(session, chat, pid, s, ai_available)
    if find_artifact(session, chat.id, profile_key(s, pid, config)) is None:
        raise AppError(
            ErrorCategory.VALIDATION, "Build this person's profile before new roasts.", 409
        )
    if _active_job(session, chat, pid) is not None:
        return profile_state(session, chat, pid, config, s, ai_available), False
    existing = latest_roasts(session, chat.id, s, pid, config)
    variant = int(existing.data.get("variant", 0)) + 1 if existing else 0  # type: ignore[call-overload]
    params = {"participant_id": pid, "config": config.model_dump(), "variant": variant}
    session.add(Job(chat_id=chat.id, kind=ROASTS_JOB, status=QUEUED, params=params))
    session.commit()
    return profile_state(session, chat, pid, config, s, ai_available), True
