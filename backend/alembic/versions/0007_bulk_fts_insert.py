"""Index uploaded messages in one bulk statement instead of a per-row insert trigger.

The per-row trigger made a 613k-message upload spend ~28 s inserting; inserting rows and then
indexing the chat with one ``INSERT ... SELECT`` takes ~7 s. ``create_chat`` now indexes in the same
transaction as the rows. Update and delete triggers are unchanged, so edits and deletions still
keep the index in sync.

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-12
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS messages_fts_insert")


def downgrade() -> None:
    op.execute(
        "CREATE TRIGGER messages_fts_insert AFTER INSERT ON messages BEGIN "
        "INSERT INTO messages_fts(rowid, text) VALUES (new.id, new.text); END"
    )
