
"""prevent duplicate pending approvals

Revision ID: dbc4ddc5d527
Revises: 3e41f779c78a
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "dbc4ddc5d527"
down_revision: Union[str, Sequence[str], None] = "3e41f779c78a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Prevent duplicate pending approvals per action."""

    op.create_index(
        "uq_approvals_one_pending_per_action",
        "approvals",
        ["action_id"],
        unique=True,
        postgresql_where=sa.text("status = 'PENDING'"),
    )


def downgrade() -> None:
    """Remove the pending approval index."""

    op.drop_index(
        "uq_approvals_one_pending_per_action",
        table_name="approvals",
    )
