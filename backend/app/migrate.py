"""Bring the database schema up to date by running Alembic migrations.

Each file in migrations/versions/ is one step ("add a column", "add an
index"...). Alembic remembers which steps a database already has (in a small
table called alembic_version) and only runs the missing ones.
"""

from pathlib import Path

from alembic import command
from alembic.config import Config

BACKEND_DIR = Path(__file__).resolve().parents[1]


def run_migrations() -> None:
    config = Config(BACKEND_DIR / "alembic.ini")
    config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    config.attributes["configure_logger"] = False
    command.upgrade(config, "head")  # "head" = the newest migration
