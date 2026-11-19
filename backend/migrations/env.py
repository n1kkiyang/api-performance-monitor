"""Alembic's entry point: connects to the database and runs migrations.

We reuse the app's own settings and engine, so migrations always talk to
the same database as the app (DATABASE_URL from .env or the environment).
"""

from logging.config import fileConfig

from alembic import context

from app.config import settings
from app.database import engine
from app.models import Base

config = context.config

# Set up logging from alembic.ini when run from the command line.
# When the app runs migrations at startup, it keeps its own logging setup.
if config.config_file_name is not None and config.attributes.get("configure_logger", True):
    fileConfig(config.config_file_name, disable_existing_loggers=False)

# Our tables, so "alembic revision --autogenerate" can compare them
# against the real database and write the differences for us.
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Print the SQL instead of running it (alembic upgrade --sql)."""
    context.configure(
        url=settings.database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Connect to the database and apply the migrations."""
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
