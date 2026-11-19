"""Shared test setup ("fixtures") used by every test file.

Tests run against a SEPARATE database, api_monitor_test, so they can freely
create and delete data without touching your real monitoring history.
"""

import os

# Must happen BEFORE importing anything from app: the app reads DATABASE_URL
# when it starts. Environment variables win over the .env file.
os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://localhost/api_monitor_test"
)

from datetime import datetime, timedelta, timezone  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.config import settings  # noqa: E402
from app.database import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.migrate import run_migrations  # noqa: E402
from app.models import Base, CheckResult, Monitor  # noqa: E402

# Safety net: refuse to run if somehow pointed at a non-test database.
assert engine.url.database.endswith("_test"), f"Refusing to test against {engine.url.database}"


@pytest.fixture(scope="session", autouse=True)
def fresh_schema():
    """Once per test run: wipe the test database and rebuild it with migrations.
    This also tests that the migrations themselves work."""
    Base.metadata.drop_all(engine)
    with engine.begin() as conn:
        conn.execute(text("DROP TABLE IF EXISTS alembic_version"))
    run_migrations()


@pytest.fixture(autouse=True)
def clean_tables(monkeypatch):
    """Before EVERY test: empty all tables, turn the login off, and don't
    wait before retries (tests should be fast)."""
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE check_results, monitors RESTART IDENTITY CASCADE"))
    monkeypatch.setattr(settings, "dashboard_password", None)
    monkeypatch.setattr(settings, "retry_delay_seconds", 0)


@pytest.fixture
def client():
    # Not used as "with TestClient(app)", so the background checker and
    # cleanup loops do NOT start. Tests stay fast and predictable.
    return TestClient(app)


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


# ---------- Helpers for creating test data directly in the database ----------

def make_monitor(db, **overrides) -> Monitor:
    values = {"name": "Test API", "url": "https://example.com/", "interval_seconds": 60}
    values.update(overrides)
    monitor = Monitor(**values)
    db.add(monitor)
    db.commit()
    db.refresh(monitor)
    return monitor


def add_result(
    db, monitor_id, *, ok=True, ms=100.0, status=200, ago=timedelta(0), degraded=False
) -> CheckResult:
    result = CheckResult(
        monitor_id=monitor_id,
        status_code=status,
        response_time_ms=ms,
        is_success=ok,
        is_degraded=degraded,
        error_message=None if ok else f"HTTP {status}",
        checked_at=datetime.now(timezone.utc) - ago,
    )
    db.add(result)
    db.commit()
    return result
