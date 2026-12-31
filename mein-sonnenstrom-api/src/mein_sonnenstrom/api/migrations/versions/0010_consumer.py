"""consumers with a meter of their own

Revision ID: 0010
Revises: 0009
"""

import sqlalchemy as sa
from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "consumer",
        sa.Column(
            "id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("pv_system_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["pv_system_id"],
            ["pv_system.id"],
            name=op.f("fk_consumer_pv_system_id_pv_system"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_consumer")),
        sa.UniqueConstraint(
            "pv_system_id", "name", name=op.f("uq_consumer_pv_system_id")
        ),
    )
    op.create_table(
        "consumer_reading",
        sa.Column("consumer_id", sa.Uuid(), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("energy_kwh", sa.Numeric(12, 3), nullable=False),
        sa.CheckConstraint(
            "energy_kwh >= 0", name=op.f("ck_consumer_reading_energy")
        ),
        sa.ForeignKeyConstraint(
            ["consumer_id"],
            ["consumer.id"],
            name=op.f("fk_consumer_reading_consumer_id_consumer"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "consumer_id", "read_at", name=op.f("pk_consumer_reading")
        ),
    )


def downgrade() -> None:
    op.drop_table("consumer_reading")
    op.drop_table("consumer")
