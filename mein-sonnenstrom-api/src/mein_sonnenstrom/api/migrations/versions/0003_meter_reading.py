"""meter reading

Revision ID: 0003
Revises: 0002
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "meter_reading",
        sa.Column(
            "id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("pv_system_id", sa.Uuid(), nullable=False),
        sa.Column("meter", sa.String(), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "energy_kwh",
            sa.Numeric(precision=12, scale=3, asdecimal=False),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "meter IN ('production', 'feed_in')",
            name=op.f("ck_meter_reading_meter"),
        ),
        sa.CheckConstraint(
            "energy_kwh >= 0", name=op.f("ck_meter_reading_energy")
        ),
        sa.ForeignKeyConstraint(
            ["pv_system_id"],
            ["pv_system.id"],
            name=op.f("fk_meter_reading_pv_system_id_pv_system"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_meter_reading")),
        sa.UniqueConstraint(
            "pv_system_id",
            "meter",
            "read_at",
            name=op.f("uq_meter_reading_pv_system_id"),
        ),
    )


def downgrade() -> None:
    op.drop_table("meter_reading")
