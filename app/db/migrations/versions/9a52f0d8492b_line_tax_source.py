"""Track whether line tax components were printed or derived."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "9a52f0d8492b"
down_revision: str | None = "4ecb95d2170a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("line_items") as batch:
        batch.add_column(
            sa.Column("tax_source", sa.String(length=10), server_default="derived", nullable=False)
        )
        batch.create_check_constraint(
            "ck_line_items_line_tax_source_valid", "tax_source IN ('printed', 'derived')"
        )


def downgrade() -> None:
    with op.batch_alter_table("line_items") as batch:
        batch.drop_constraint("ck_line_items_line_tax_source_valid", type_="check")
        batch.drop_column("tax_source")
