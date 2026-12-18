"""Alembic environment: the API's engine and models, online only."""

from alembic import context
from sqlalchemy import text

from mein_sonnenstrom.api.db import engine
from mein_sonnenstrom.api.models import Base

# any constant; only one migration run at a time holds this lock
LOCK_ID = 7_265_837

with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        # several pods may start at once; released with the transaction
        connection.execute(
            text("SELECT pg_advisory_xact_lock(:id)"), {"id": LOCK_ID}
        )
        context.run_migrations()
