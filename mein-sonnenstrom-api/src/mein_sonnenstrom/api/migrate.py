"""Brings the database to the newest schema.

Runs as init container before the API starts:
    python -m mein_sonnenstrom.api.migrate
"""

from alembic import command
from alembic.config import Config


def main() -> None:
    config = Config()
    config.set_main_option(
        "script_location", "mein_sonnenstrom.api:migrations"
    )
    command.upgrade(config, "head")
    print("database schema is up to date")


if __name__ == "__main__":
    main()
