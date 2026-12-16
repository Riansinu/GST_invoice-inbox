"""Track when a document entered processing for crash recovery."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "4ecb95d2170a"
down_revision: str | None = "ffaa36a48661"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "documents",
        sa.Column("processing_started_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("documents", "processing_started_at")
