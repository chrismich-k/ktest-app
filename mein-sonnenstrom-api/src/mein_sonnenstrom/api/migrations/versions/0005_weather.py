"""weather

Revision ID: 0005
Revises: 0004
"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "weather_location",
        sa.Column(
            "id", sa.Integer(), sa.Identity(always=True), nullable=False
        ),
        sa.Column(
            "latitude",
            sa.Numeric(precision=4, scale=2, asdecimal=False),
            nullable=False,
        ),
        sa.Column(
            "longitude",
            sa.Numeric(precision=4, scale=2, asdecimal=False),
            nullable=False,
        ),
        sa.Column(
            "forecast_updated_at", sa.DateTime(timezone=True), nullable=True
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_weather_location")),
        sa.UniqueConstraint(
            "latitude", "longitude", name=op.f("uq_weather_location_latitude")
        ),
    )
    op.create_table(
        "weather_hour",
        sa.Column("location_id", sa.Integer(), nullable=False),
        sa.Column("source", sa.String(), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("global_horizontal", sa.REAL(), nullable=False),
        sa.Column("direct_normal", sa.REAL(), nullable=False),
        sa.Column("diffuse_horizontal", sa.REAL(), nullable=False),
        sa.Column("temperature", sa.REAL(), nullable=False),
        sa.Column("wind_speed", sa.REAL(), nullable=False),
        sa.ForeignKeyConstraint(
            ["location_id"],
            ["weather_location.id"],
            name=op.f("fk_weather_hour_location_id_weather_location"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "location_id", "source", "ends_at", name=op.f("pk_weather_hour")
        ),
    )
    op.create_table(
        "weather_series",
        sa.Column("location_id", sa.Integer(), nullable=False),
        sa.Column("source", sa.String(), nullable=False),
        sa.Column("first_day", sa.Date(), nullable=False),
        sa.Column("last_day", sa.Date(), nullable=False),
        sa.ForeignKeyConstraint(
            ["location_id"],
            ["weather_location.id"],
            name=op.f("fk_weather_series_location_id_weather_location"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "location_id", "source", name=op.f("pk_weather_series")
        ),
    )


def downgrade() -> None:
    op.drop_table("weather_series")
    op.drop_table("weather_hour")
    op.drop_table("weather_location")
