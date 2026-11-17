"""Data retention: delete old check results so the database doesn't grow forever.

One monitor checked every 10 seconds creates 8,640 rows a day. Without
cleanup that's over 3 million rows a year, for just one monitor.
"""

import asyncio
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete

from app.config import settings
from app.database import SessionLocal
from app.models import CheckResult

# "uvicorn.error" is the logger the server already prints to your terminal
# (despite the name, it's used for normal info messages too).
logger = logging.getLogger("uvicorn.error")


def delete_old_results() -> int:
    """Delete results older than `retention_days`. Returns how many were deleted."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=settings.retention_days)
    with SessionLocal() as db:
        # One DELETE statement: PostgreSQL removes all matching rows itself,
        # without loading them into Python first.
        result = db.execute(delete(CheckResult).where(CheckResult.checked_at < cutoff))
        db.commit()
        return result.rowcount


async def run_cleanup() -> None:
    """Loop forever: clean up once at startup, then every `cleanup_interval_seconds`."""
    while True:
        try:
            deleted = await asyncio.to_thread(delete_old_results)
            if deleted:
                logger.info(
                    "Cleanup: deleted %d check results older than %d days",
                    deleted,
                    settings.retention_days,
                )
        except Exception:
            logger.exception("Cleanup failed")
        await asyncio.sleep(settings.cleanup_interval_seconds)
