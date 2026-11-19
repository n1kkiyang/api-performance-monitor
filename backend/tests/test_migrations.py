"""Tests for database migrations: going back and forth must keep data correct."""

from datetime import datetime, timezone

from alembic import command
from sqlalchemy import text

from app.database import engine
from app.migrate import BACKEND_DIR
from alembic.config import Config

BEFORE_LAST_CHECKED_AT = "8299d3ec3f20"


def alembic_config() -> Config:
    config = Config(BACKEND_DIR / "alembic.ini")
    config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    config.attributes["configure_logger"] = False
    return config


def test_last_checked_at_is_backfilled_from_history():
    config = alembic_config()
    # Go back to the schema before last_checked_at existed...
    command.downgrade(config, BEFORE_LAST_CHECKED_AT)
    try:
        # ...add data the old way (raw SQL: the Python models are newer)...
        with engine.begin() as conn:
            conn.execute(text("INSERT INTO monitors (id, name, url, method, interval_seconds, is_active) VALUES (1, 'a', 'https://a.com/', 'GET', 60, true), (2, 'b', 'https://b.com/', 'GET', 60, true)"))
            conn.execute(text("INSERT INTO check_results (monitor_id, is_success, checked_at) VALUES (1, true, '2026-01-01 10:00+00'), (1, true, '2026-01-01 11:00+00')"))
    finally:
        # ...then upgrade again, exactly like your real database did.
        command.upgrade(config, "head")

    with engine.connect() as conn:
        rows = dict(conn.execute(text("SELECT id, last_checked_at FROM monitors ORDER BY id")).all())
    # Same moment regardless of time zone: compare datetimes, not text.
    assert rows[1] == datetime(2026, 1, 1, 11, 0, tzinfo=timezone.utc)  # newest check
    assert rows[2] is None  # never checked
