"""pv system and pv array

Revision ID: 0001
Revises:
"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "pv_system",
        sa.Column(
            "id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("owner_sub", sa.String(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("postal_code", sa.String(), nullable=True),
        sa.Column("commissioned_on", sa.Date(), nullable=True),
        sa.Column(
            "inverter_power_kw",
            sa.Numeric(precision=10, scale=3, asdecimal=False),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "inverter_power_kw > 0", name=op.f("ck_pv_system_inverter_power")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_pv_system")),
    )
    op.create_index(
        op.f("ix_pv_system_owner_sub"),
        "pv_system",
        ["owner_sub"],
        unique=False,
    )
    op.create_table(
        "pv_array",
        sa.Column(
            "id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("pv_system_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column(
            "peak_power_kwp",
            sa.Numeric(precision=10, scale=3, asdecimal=False),
            nullable=False,
        ),
        sa.Column(
            "tilt_deg",
            sa.Numeric(precision=4, scale=1, asdecimal=False),
            nullable=True,
        ),
        sa.Column(
            "azimuth_deg",
            sa.Numeric(precision=4, scale=1, asdecimal=False),
            nullable=True,
        ),
        sa.CheckConstraint(
            "azimuth_deg >= 0 AND azimuth_deg < 360",
            name=op.f("ck_pv_array_azimuth"),
        ),
        sa.CheckConstraint(
            "peak_power_kwp > 0", name=op.f("ck_pv_array_peak_power")
        ),
        sa.CheckConstraint(
            "tilt_deg BETWEEN 0 AND 90", name=op.f("ck_pv_array_tilt")
        ),
        sa.ForeignKeyConstraint(
            ["pv_system_id"],
            ["pv_system.id"],
            name=op.f("fk_pv_array_pv_system_id_pv_system"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_pv_array")),
    )
    op.create_index(
        op.f("ix_pv_array_pv_system_id"),
        "pv_array",
        ["pv_system_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_pv_array_pv_system_id"), table_name="pv_array")
    op.drop_table("pv_array")
    op.drop_index(op.f("ix_pv_system_owner_sub"), table_name="pv_system")
    op.drop_table("pv_system")
