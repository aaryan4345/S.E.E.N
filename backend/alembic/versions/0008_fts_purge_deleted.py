"""Purge search-index leftovers of chats deleted before deletions were scrubbed.

Deleting a message from an FTS5 index only records a tombstone; the indexed words stay in the
index's pages until segments merge. Since this revision, every deletion runs the index ``optimize``
command and SQLite ``secure_delete`` zeroes the freed pages (``app.db.session.scrub_after_delete``).
FTS5's own ``secure-delete`` option was measured and rejected: it made deleting a 150k-message chat
take ~13 s instead of ~2 s. This one-time rebuild removes anything left from earlier deletions.

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-12
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("INSERT INTO messages_fts(messages_fts) VALUES ('rebuild')")


def downgrade() -> None:
    pass  # nothing to undo: the index content is equivalent
