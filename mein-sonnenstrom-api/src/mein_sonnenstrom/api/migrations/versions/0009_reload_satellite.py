"""load the satellite data again, now from the right cells

Up to here it came from a single cell, often not even the one around the
place, see open_meteo.satellite_cells. The two must not be mixed in one
series, so update_weather.py loads all of it again in its next runs.

Revision ID: 0009
Revises: 0008
"""

from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("DELETE FROM weather_hour WHERE source = 'satellite'")
    op.execute("DELETE FROM weather_series WHERE source = 'satellite'")


def downgrade() -> None:
    """The older version also has to load its own cell again."""
    upgrade()
