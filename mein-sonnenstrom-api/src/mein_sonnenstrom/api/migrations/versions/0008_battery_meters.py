"""meters of a battery

Revision ID: 0008
Revises: 0007
"""

from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

METER_CHECK = op.f("ck_meter_reading_meter")


def upgrade() -> None:
    op.drop_constraint(METER_CHECK, "meter_reading", type_="check")
    op.create_check_constraint(
        METER_CHECK,
        "meter_reading",
        "meter IN ('production', 'feed_in', 'grid_import',"
        " 'battery_charge', 'battery_discharge')",
    )


def downgrade() -> None:
    """Fails if there are readings of a battery: delete them first."""
    op.drop_constraint(METER_CHECK, "meter_reading", type_="check")
    op.create_check_constraint(
        METER_CHECK,
        "meter_reading",
        "meter IN ('production', 'feed_in', 'grid_import')",
    )
