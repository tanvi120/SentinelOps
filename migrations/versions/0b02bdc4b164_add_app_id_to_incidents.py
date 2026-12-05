
"""add app id to incidents

Revision ID: 0b02bdc4b164
Revises: 05c4f2d7b1cc
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0b02bdc4b164"
down_revision: Union[str, Sequence[str], None] = "05c4f2d7b1cc"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "incidents",
        sa.Column("app_id", sa.Integer(), nullable=True)
    )

    op.create_index(
        "ix_incidents_app_id",
        "incidents",
        ["app_id"],
        unique=False
    )

    op.create_foreign_key(
        "fk_incidents_app_id_monitored_apps",
        "incidents",
        "monitored_apps",
        ["app_id"],
        ["id"],
        ondelete="SET NULL"
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_incidents_app_id_monitored_apps",
        "incidents",
        type_="foreignkey"
    )

    op.drop_index(
        "ix_incidents_app_id",
        table_name="incidents"
    )

    op.drop_column("incidents", "app_id")
