"""Store and look up validated AI results under their full cache key."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models import Artifact

NO_CONFIG = "-"


@dataclass(frozen=True)
class ArtifactKey:
    kind: str
    subject: str
    prompt_version: str
    schema_version: str
    model_id: str
    config_hash: str = NO_CONFIG


def find_artifact(session: Session, chat_id: str, key: ArtifactKey) -> Artifact | None:
    return session.scalar(
        select(Artifact).where(
            Artifact.chat_id == chat_id,
            Artifact.kind == key.kind,
            Artifact.subject == key.subject,
            Artifact.prompt_version == key.prompt_version,
            Artifact.schema_version == key.schema_version,
            Artifact.model_id == key.model_id,
            Artifact.config_hash == key.config_hash,
        )
    )


def save_artifact(
    session: Session, chat_id: str, key: ArtifactKey, data: dict[str, object]
) -> Artifact:
    """Insert, or return the existing row if an identical key was saved concurrently."""
    artifact = Artifact(
        chat_id=chat_id,
        kind=key.kind,
        subject=key.subject,
        prompt_version=key.prompt_version,
        schema_version=key.schema_version,
        model_id=key.model_id,
        config_hash=key.config_hash,
        data=data,
    )
    session.add(artifact)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        existing = find_artifact(session, chat_id, key)
        if existing is None:
            raise
        return existing
    return artifact


def replace_artifact(
    session: Session, chat_id: str, key: ArtifactKey, data: dict[str, object]
) -> Artifact:
    """Swap the stored result for one key in a single transaction (used by regeneration)."""
    existing = find_artifact(session, chat_id, key)
    if existing is not None:
        session.delete(existing)
        session.flush()
    return save_artifact(session, chat_id, key, data)


def latest_artifact(session: Session, chat_id: str, kind: str) -> Artifact | None:
    return session.scalar(
        select(Artifact)
        .where(Artifact.chat_id == chat_id, Artifact.kind == kind)
        .order_by(Artifact.created_at.desc())
        .limit(1)
    )
