"""pv system location

Revision ID: 0004
Revises: 0003
"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "pv_system", sa.Column("municipality_key", sa.String(), nullable=True)
    )
    op.add_column(
        "pv_system",
        sa.Column(
            "latitude",
            sa.Numeric(precision=4, scale=2, asdecimal=False),
            nullable=True,
        ),
    )
    op.add_column(
        "pv_system",
        sa.Column(
            "longitude",
            sa.Numeric(precision=4, scale=2, asdecimal=False),
            nullable=True,
        ),
    )
    op.create_check_constraint(
        op.f("ck_pv_system_coordinates"),
        "pv_system",
        "(latitude IS NULL) = (longitude IS NULL)",
    )


def downgrade() -> None:
    op.drop_constraint(
        op.f("ck_pv_system_coordinates"), "pv_system", type_="check"
    )
    op.drop_column("pv_system", "longitude")
    op.drop_column("pv_system", "latitude")
    op.drop_column("pv_system", "municipality_key")
