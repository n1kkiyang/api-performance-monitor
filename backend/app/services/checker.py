"""The background checker: pings each monitor's URL on a timer and saves the result.

How it works, in a loop that runs forever:
  1. Every few seconds, ask the database which monitors are "due"
     (never checked, or last checked longer ago than their interval).
  2. Check all due monitors at the same time (concurrently).
  3. Save the results.
"""

import asyncio
import logging
import time
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import func, select

from app.config import settings
from app.database import SessionLocal
from app.models import CheckResult, Monitor

logger = logging.getLogger(__name__)


def find_due_monitors() -> list[dict]:
    """Return the active monitors that need checking right now."""
    now = datetime.now(timezone.utc)
    with SessionLocal() as db:
        # For each active monitor, also fetch the time of its latest check.
        # outerjoin keeps monitors that have never been checked (last = None).
        rows = db.execute(
            select(Monitor, func.max(CheckResult.checked_at))
            .outerjoin(CheckResult)
            .where(Monitor.is_active)
            .group_by(Monitor.id)
        ).all()

    due = []
    for monitor, last_checked in rows:
        if last_checked is None or now - last_checked >= timedelta(
            seconds=monitor.interval_seconds
        ):
            # Copy out plain values so we don't hold database objects
            # after the session is closed.
            due.append({"id": monitor.id, "url": monitor.url, "method": monitor.method})
    return due


async def check_one(client: httpx.AsyncClient, monitor: dict) -> dict:
    """Make one request to a monitor's URL and measure how long it took."""
    checked_at = datetime.now(timezone.utc)
    start = time.perf_counter()  # a precise stopwatch
    try:
        response = await client.request(monitor["method"], monitor["url"])
        elapsed_ms = (time.perf_counter() - start) * 1000
        return {
            "monitor_id": monitor["id"],
            "status_code": response.status_code,
            "response_time_ms": round(elapsed_ms, 2),
            # 2xx and 3xx count as success; 4xx/5xx mean something is wrong.
            "is_success": response.status_code < 400,
            "error_message": None
            if response.status_code < 400
            else f"HTTP {response.status_code}",
            "checked_at": checked_at,
        }
    except httpx.TimeoutException:
        error = f"Timed out after {settings.request_timeout_seconds:g}s"
    except httpx.RequestError as exc:
        # DNS failure, connection refused, SSL problem, ...
        error = f"{type(exc).__name__}: {exc}" if str(exc) else type(exc).__name__

    # We only get here if the request failed: no status code, no timing.
    return {
        "monitor_id": monitor["id"],
        "status_code": None,
        "response_time_ms": None,
        "is_success": False,
        "error_message": error,
        "checked_at": checked_at,
    }


def save_results(results: list[dict]) -> None:
    with SessionLocal() as db:
        db.add_all(CheckResult(**r) for r in results)
        db.commit()


async def run_due_checks(client: httpx.AsyncClient) -> None:
    # Database calls here are "blocking" (they make Python wait).
    # asyncio.to_thread runs them on a side thread so the web server
    # keeps answering requests in the meantime.
    due = await asyncio.to_thread(find_due_monitors)
    if not due:
        return
    # gather = run all the checks at the same time and wait for all of them.
    # 10 monitors take about as long as the slowest one, not the sum of all.
    results = await asyncio.gather(*(check_one(client, m) for m in due))
    await asyncio.to_thread(save_results, results)


async def run_checker() -> None:
    """Loop forever. Started when the app starts, cancelled when it stops."""
    async with httpx.AsyncClient(
        timeout=settings.request_timeout_seconds,
        follow_redirects=True,
        headers={"User-Agent": "api-performance-monitor/0.1"},
    ) as client:
        while True:
            try:
                await run_due_checks(client)
            except Exception:
                # Never let one bad round kill the checker forever.
                logger.exception("Checker round failed")
            await asyncio.sleep(settings.checker_tick_seconds)
