"""what the grid operator pays for energy fed in

Revision ID: 0012
Revises: 0011
"""

import sqlalchemy as sa
from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "feed_in_tariff",
        sa.Column("pv_system_id", sa.Uuid(), nullable=False),
        sa.Column("valid_from", sa.Date(), nullable=False),
        sa.Column("energy_price_ct", sa.Numeric(6, 3), nullable=False),
        sa.CheckConstraint(
            "energy_price_ct >= 0", name=op.f("ck_feed_in_tariff_price")
        ),
        sa.ForeignKeyConstraint(
            ["pv_system_id"],
            ["pv_system.id"],
            name=op.f("fk_feed_in_tariff_pv_system_id_pv_system"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "pv_system_id", "valid_from", name=op.f("pk_feed_in_tariff")
        ),
    )


def downgrade() -> None:
    op.drop_table("feed_in_tariff")
