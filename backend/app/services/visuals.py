"""Session-scoped visual state and safe image delivery."""

from __future__ import annotations

from typing import Any, cast

from fastapi import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AppError, ErrorCategory
from app.db.models import Chat, ImageAsset, Job
from app.pipeline.universe import universe_key
from app.pipeline.universe_schema import UniverseConfig, UniverseStored
from app.pipeline.visuals import VISUAL_JOB, make_visual_spec
from app.schemas.analysis import JobOut
from app.schemas.visuals import VisualAssetOut, VisualSpec, VisualState
from app.services.analysis import AI_CONSENT_REQUIRED
from app.services.artifacts import find_artifact
from app.services.image_storage import image_path


def visual_state(
    session: Session,
    chat: Chat,
    settings: Settings,
    config: UniverseConfig,
    subject: str,
    ai_available: bool,
) -> VisualState:
    universe = find_artifact(session, chat.id, universe_key(settings.gemini_text_model, config))
    draft: UniverseStored | None = None
    if universe is not None:
        values = cast(dict[str, Any], universe.data)
        draft = UniverseStored.model_validate(values["result"])
        if subject != "poster" and subject not in {c.participant_id for c in draft.cast}:
            raise AppError(ErrorCategory.NOT_FOUND, "Character not found.", 404)
    asset = (
        session.scalar(
            select(ImageAsset).where(
                ImageAsset.universe_artifact_id == universe.id,
                ImageAsset.subject == subject,
            )
        )
        if universe is not None
        else None
    )
    job = _latest_job(session, chat.id, universe.id, subject) if universe is not None else None
    status = (
        "ready"
        if asset
        else "queued"
        if job and job.status == "queued"
        else "running"
        if job and job.status == "running"
        else "unavailable"
        if job and job.error_category == "image_generation_unavailable"
        else "failed"
        if job and job.status == "failed"
        else "not_started"
    )
    spec = (
        VisualSpec.model_validate(asset.visual_spec)
        if asset
        else (make_visual_spec(config, draft, subject)[0] if draft is not None else None)
    )
    asset_out = (
        VisualAssetOut(
            id=asset.id,
            subject=asset.subject,
            mime_type=asset.mime_type,
            url=f"/api/chats/{chat.id}/images/{asset.id}",
            visual_spec=VisualSpec.model_validate(asset.visual_spec),
            created_at=asset.created_at,
        )
        if asset
        else None
    )
    return VisualState(
        status=status,
        config=config,
        subject=subject,
        ai_available=ai_available,
        job=JobOut.model_validate(job, from_attributes=True) if job else None,
        asset=asset_out,
        visual_spec=spec,
    )


def start_visual(
    session: Session,
    chat: Chat,
    settings: Settings,
    config: UniverseConfig,
    subject: str,
    ai_available: bool,
) -> tuple[VisualState, bool]:
    if chat.chat_type != "group":
        raise AppError(ErrorCategory.VALIDATION, "Universe artwork is for group chats.", 422)
    if not ai_available:
        raise AppError(ErrorCategory.AI_UNAVAILABLE, "AI image generation is not configured.", 503)
    if chat.ai_consent_at is None:
        raise AppError(ErrorCategory.CONSENT_REQUIRED, AI_CONSENT_REQUIRED, 400)
    state = visual_state(session, chat, settings, config, subject, ai_available)
    if state.status in {"ready", "queued", "running"}:
        return state, False
    universe = find_artifact(session, chat.id, universe_key(settings.gemini_text_model, config))
    if universe is None:
        raise AppError(ErrorCategory.VALIDATION, "Create this fictional universe first.", 409)
    session.add(
        Job(
            chat_id=chat.id,
            kind=VISUAL_JOB,
            status="queued",
            params={"universe_artifact_id": universe.id, "subject": subject},
        )
    )
    session.commit()
    return visual_state(session, chat, settings, config, subject, ai_available), True


def get_image_response(session: Session, chat: Chat, settings: Settings, image_id: str) -> Response:
    asset = session.scalar(
        select(ImageAsset).where(ImageAsset.id == image_id, ImageAsset.chat_id == chat.id)
    )
    if asset is None:
        raise AppError(ErrorCategory.NOT_FOUND, "Image not found.", 404)
    path = image_path(settings.data_dir, chat.id, asset.storage_key)
    if not path.is_file():
        raise AppError(ErrorCategory.NOT_FOUND, "Image not found.", 404)
    from fastapi.responses import FileResponse

    return FileResponse(
        path,
        media_type=asset.mime_type,
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )


def _latest_job(session: Session, chat_id: str, artifact_id: str, subject: str) -> Job | None:
    rows = session.scalars(
        select(Job)
        .where(Job.chat_id == chat_id, Job.kind == VISUAL_JOB)
        .order_by(Job.created_at.desc())
    )
    return next(
        (
            job
            for job in rows
            if job.params.get("universe_artifact_id") == artifact_id
            and job.params.get("subject") == subject
        ),
        None,
    )
