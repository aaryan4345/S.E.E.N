"""generated image assets

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-12

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "image_assets",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("chat_id", sa.String(length=36), nullable=False),
        sa.Column("universe_artifact_id", sa.String(length=36), nullable=False),
        sa.Column("subject", sa.String(length=80), nullable=False),
        sa.Column("storage_key", sa.String(length=80), nullable=False),
        sa.Column("mime_type", sa.String(length=40), nullable=False),
        sa.Column("model_id", sa.String(length=80), nullable=False),
        sa.Column("prompt_hash", sa.String(length=64), nullable=False),
        sa.Column("visual_spec", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["chat_id"], ["chats.id"], ondelete="CASCADE", name="fk_image_assets_chat_id_chats"
        ),
        sa.ForeignKeyConstraint(
            ["universe_artifact_id"],
            ["artifacts.id"],
            ondelete="CASCADE",
            name="fk_image_assets_universe_artifact_id_artifacts",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_image_assets"),
        sa.UniqueConstraint("storage_key", name="uq_image_assets_storage_key"),
        sa.UniqueConstraint(
            "universe_artifact_id", "subject", name="uq_image_assets_universe_artifact_id"
        ),
    )
    op.create_index("ix_image_assets_chat_id", "image_assets", ["chat_id"])
    op.create_index(
        "ix_image_assets_universe_artifact_id", "image_assets", ["universe_artifact_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_image_assets_universe_artifact_id", table_name="image_assets")
    op.drop_index("ix_image_assets_chat_id", table_name="image_assets")
    op.drop_table("image_assets")
