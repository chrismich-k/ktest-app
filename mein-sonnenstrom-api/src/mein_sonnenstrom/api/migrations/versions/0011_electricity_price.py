"""what electricity from the grid costs

Revision ID: 0011
Revises: 0010
"""

import sqlalchemy as sa
from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "electricity_price",
        sa.Column("pv_system_id", sa.Uuid(), nullable=False),
        sa.Column("valid_from", sa.Date(), nullable=False),
        sa.Column("energy_price_ct", sa.Numeric(6, 3), nullable=False),
        sa.Column("base_price_eur_per_year", sa.Numeric(7, 2), nullable=False),
        sa.CheckConstraint(
            "energy_price_ct >= 0 AND base_price_eur_per_year >= 0",
            name=op.f("ck_electricity_price_prices"),
        ),
        sa.ForeignKeyConstraint(
            ["pv_system_id"],
            ["pv_system.id"],
            name=op.f("fk_electricity_price_pv_system_id_pv_system"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "pv_system_id", "valid_from", name=op.f("pk_electricity_price")
        ),
    )


def downgrade() -> None:
    op.drop_table("electricity_price")
