"""grid import meter, several device keys per PV system

Revision ID: 0007
Revises: 0006
"""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None

METER_CHECK = op.f("ck_meter_reading_meter")


def upgrade() -> None:
    op.drop_constraint(METER_CHECK, "meter_reading", type_="check")
    op.create_check_constraint(
        METER_CHECK,
        "meter_reading",
        "meter IN ('production', 'feed_in', 'grid_import')",
    )
    # existing keys stay valid
    op.add_column(
        "device_key",
        sa.Column(
            "id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
    )
    op.add_column(
        "device_key",
        sa.Column("name", sa.String(), server_default="Gerät", nullable=False),
    )
    op.drop_constraint(op.f("pk_device_key"), "device_key", type_="primary")
    op.create_primary_key(op.f("pk_device_key"), "device_key", ["id"])
    op.create_index(
        op.f("ix_device_key_pv_system_id"), "device_key", ["pv_system_id"]
    )


def downgrade() -> None:
    """Fails if a PV system has several keys or readings of grid import:
    delete them first."""
    op.drop_index(op.f("ix_device_key_pv_system_id"), "device_key")
    op.drop_constraint(op.f("pk_device_key"), "device_key", type_="primary")
    op.create_primary_key(
        op.f("pk_device_key"), "device_key", ["pv_system_id"]
    )
    op.drop_column("device_key", "name")
    op.drop_column("device_key", "id")
    op.drop_constraint(METER_CHECK, "meter_reading", type_="check")
    op.create_check_constraint(
        METER_CHECK, "meter_reading", "meter IN ('production', 'feed_in')"
    )
