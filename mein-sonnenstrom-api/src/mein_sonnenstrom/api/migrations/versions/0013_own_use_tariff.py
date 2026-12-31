"""what is paid for energy used in the house itself

Revision ID: 0013
Revises: 0012
"""

import sqlalchemy as sa
from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "feed_in_tariff",
        sa.Column("own_use_price_ct", sa.Numeric(6, 3), nullable=True),
    )
    op.create_check_constraint(
        op.f("ck_feed_in_tariff_own_use_price"),
        "feed_in_tariff",
        "own_use_price_ct >= 0",
    )


def downgrade() -> None:
    op.drop_constraint(
        op.f("ck_feed_in_tariff_own_use_price"), "feed_in_tariff"
    )
    op.drop_column("feed_in_tariff", "own_use_price_ct")
