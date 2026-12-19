"""mastr unit

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "mastr_unit",
        sa.Column("mastr_number", sa.String(), nullable=False),
        sa.Column("changed_on", sa.Date(), nullable=True),
        sa.Column("operating_status", sa.String(), nullable=True),
        sa.Column("postal_code", sa.String(), nullable=True),
        sa.Column("commissioned_on", sa.Date(), nullable=True),
        sa.Column(
            "gross_power_kwp",
            sa.Numeric(precision=12, scale=3, asdecimal=False),
            nullable=False,
        ),
        sa.Column(
            "net_power_kw",
            sa.Numeric(precision=12, scale=3, asdecimal=False),
            nullable=True,
        ),
        sa.Column(
            "inverter_power_kw",
            sa.Numeric(precision=12, scale=3, asdecimal=False),
            nullable=True,
        ),
        sa.Column("module_count", sa.Integer(), nullable=True),
        sa.Column("main_direction", sa.String(), nullable=True),
        sa.Column("main_tilt", sa.String(), nullable=True),
        sa.Column("secondary_direction", sa.String(), nullable=True),
        sa.Column("secondary_tilt", sa.String(), nullable=True),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("mastr_number", name=op.f("pk_mastr_unit")),
    )
    op.add_column(
        "pv_array", sa.Column("mastr_number", sa.String(), nullable=True)
    )
    op.create_index(
        op.f("ix_pv_array_mastr_number"),
        "pv_array",
        ["mastr_number"],
        unique=False,
    )
    op.create_foreign_key(
        op.f("fk_pv_array_mastr_number_mastr_unit"),
        "pv_array",
        "mastr_unit",
        ["mastr_number"],
        ["mastr_number"],
    )


def downgrade() -> None:
    op.drop_constraint(
        op.f("fk_pv_array_mastr_number_mastr_unit"),
        "pv_array",
        type_="foreignkey",
    )
    op.drop_index(op.f("ix_pv_array_mastr_number"), table_name="pv_array")
    op.drop_column("pv_array", "mastr_number")
    op.drop_table("mastr_unit")
