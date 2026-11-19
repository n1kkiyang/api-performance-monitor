"""The background checker: pings each monitor's URL on a timer and saves the result.

How it works, in a loop that runs forever:
  1. Every few seconds, ask the database which monitors are "due"
     (never checked, or last checked longer ago than their interval).
  2. Check the due monitors at the same time (up to a limit), retrying
     once if a failure looks temporary.
  3. Judge each response with the monitor's rules (expected status,
     slow threshold) and save the results.
"""

import asyncio
import logging
import time
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import select, update

from app.config import settings
from app.database import SessionLocal
from app.models import CheckResult, Monitor
from app.services.stats import LATEST_SQL
from app.services.url_safety import BlockedTargetError, guard_request

logger = logging.getLogger(__name__)


def find_due_monitors() -> list[dict]:
    """Return the active monitors that need checking right now."""
    now = datetime.now(timezone.utc)
    with SessionLocal() as db:
        # Only reads the small monitors table: each monitor remembers
        # when it was last checked (last_checked_at).
        monitors = db.scalars(select(Monitor).where(Monitor.is_active)).all()

    due = []
    for monitor in monitors:
        last_checked = monitor.last_checked_at
        if last_checked is None or now - last_checked >= timedelta(
            seconds=monitor.interval_seconds
        ):
            # Copy out plain values so we don't hold database objects
            # after the session is closed.
            due.append(
                {
                    "id": monitor.id,
                    "url": monitor.url,
                    "method": monitor.method,
                    "expected_status_code": monitor.expected_status_code,
                    "degraded_threshold_ms": monitor.degraded_threshold_ms,
                }
            )
    return due


def judge(monitor: dict, status_code: int, elapsed_ms: float) -> dict:
    """Decide what a response means, using the monitor's success rules."""
    expected = monitor.get("expected_status_code")
    if expected is not None:
        is_success = status_code == expected
        error = None if is_success else f"HTTP {status_code} (expected {expected})"
    else:
        # Default rule: 2xx and 3xx are fine; 4xx/5xx mean something is wrong.
        is_success = status_code < 400
        error = None if is_success else f"HTTP {status_code}"

    threshold = monitor.get("degraded_threshold_ms")
    is_degraded = is_success and threshold is not None and elapsed_ms > threshold
    return {"is_success": is_success, "is_degraded": is_degraded, "error_message": error}


async def attempt(client: httpx.AsyncClient, monitor: dict) -> dict:
    """Make ONE request to the monitor's URL and measure how long it took."""
    start = time.perf_counter()  # a precise stopwatch
    try:
        response = await client.request(monitor["method"], monitor["url"])
    except BlockedTargetError as exc:
        error = str(exc)  # "Blocked: 127.0.0.1 is a private or reserved address"
    except httpx.TimeoutException:
        error = f"Timed out after {settings.request_timeout_seconds:g}s"
    except httpx.RequestError as exc:
        # DNS failure, connection refused, SSL problem, ...
        error = f"{type(exc).__name__}: {exc}" if str(exc) else type(exc).__name__
    else:
        elapsed_ms = (time.perf_counter() - start) * 1000
        return {
            "status_code": response.status_code,
            "response_time_ms": round(elapsed_ms, 2),
            **judge(monitor, response.status_code, elapsed_ms),
        }

    # We only get here if the request failed: no status code, no timing.
    return {
        "status_code": None,
        "response_time_ms": None,
        "is_success": False,
        "is_degraded": False,
        "error_message": error,
    }


def worth_retrying(outcome: dict) -> bool:
    """Retry only problems that are often temporary: no response at all
    (network blip, timeout) or a 5xx server error. A 404 won't fix itself
    in 2 seconds, so retrying it would just waste time."""
    if outcome["is_success"]:
        return False
    if (outcome["error_message"] or "").startswith("Blocked:"):
        return False  # blocked on purpose: retrying gives the same answer
    status = outcome["status_code"]
    return status is None or status >= 500


async def check_one(client: httpx.AsyncClient, monitor: dict) -> dict:
    """Check a monitor, retrying once if the failure looks temporary."""
    checked_at = datetime.now(timezone.utc)  # when this check started
    outcome = await attempt(client, monitor)
    attempts = 1
    if worth_retrying(outcome):
        await asyncio.sleep(settings.retry_delay_seconds)
        outcome = await attempt(client, monitor)  # the second try decides
        attempts = 2
    return {"monitor_id": monitor["id"], "checked_at": checked_at, "attempts": attempts, **outcome}


def state_of(is_success: bool | None, is_degraded: bool | None) -> str | None:
    if is_success is None:
        return None
    if not is_success:
        return "DOWN"
    return "SLOW" if is_degraded else "UP"


def log_status_changes(db, results: list[dict]) -> None:
    """Write a log line only when a monitor's state CHANGES (e.g. UP -> DOWN),
    not on every check - otherwise the log would be thousands of lines."""
    ids = [r["monitor_id"] for r in results]
    before = {row.monitor_id: state_of(row.is_success, row.is_degraded)
              for row in db.execute(LATEST_SQL, {"ids": ids})}
    names = dict(db.execute(select(Monitor.id, Monitor.name).where(Monitor.id.in_(ids))).all())
    for r in results:
        old, new = before.get(r["monitor_id"]), state_of(r["is_success"], r["is_degraded"])
        if old == new or (old is None and new == "UP"):
            continue  # unchanged, or a brand-new monitor that's simply fine
        name = names.get(r["monitor_id"], r["monitor_id"])
        if new == "DOWN":
            logger.warning("Monitor %r is DOWN: %s", name, r["error_message"])
        elif new == "SLOW":
            logger.warning("Monitor %r is SLOW: %s ms", name, r["response_time_ms"])
        else:
            logger.info("Monitor %r is UP again (was %s)", name, old)


def save_results(results: list[dict]) -> None:
    """Store the results and remember on each monitor when it was checked.
    Both happen in one transaction: either everything is saved or nothing."""
    with SessionLocal() as db:
        log_status_changes(db, results)  # compare with the previous check first
        db.add_all(CheckResult(**r) for r in results)
        for r in results:
            db.execute(
                update(Monitor)
                .where(Monitor.id == r["monitor_id"])
                .values(last_checked_at=r["checked_at"])
            )
        db.commit()


async def check_all(client: httpx.AsyncClient, monitors: list[dict]) -> list[dict]:
    """Check many monitors at the same time, but at most
    `max_concurrent_checks` at once.

    A Semaphore is like a parking lot with N spaces: each check takes a
    space while it runs; when the lot is full, the next check waits."""
    limit = asyncio.Semaphore(settings.max_concurrent_checks)

    async def limited(monitor: dict) -> dict:
        async with limit:
            return await check_one(client, monitor)

    # gather = start them all and wait for every one to finish.
    return await asyncio.gather(*(limited(m) for m in monitors))


async def run_due_checks(client: httpx.AsyncClient) -> None:
    # Database calls here are "blocking" (they make Python wait).
    # asyncio.to_thread runs them on a side thread so the web server
    # keeps answering requests in the meantime.
    due = await asyncio.to_thread(find_due_monitors)
    if not due:
        return
    results = await check_all(client, due)
    await asyncio.to_thread(save_results, results)


async def run_checker() -> None:
    """Loop forever. Started when the app starts, cancelled when it stops."""
    async with httpx.AsyncClient(
        timeout=settings.request_timeout_seconds,
        follow_redirects=True,
        headers={"User-Agent": "api-performance-monitor/0.1"},
        # Runs before every request AND every redirect: blocks private targets.
        event_hooks={"request": [guard_request]},
    ) as client:
        while True:
            try:
                await run_due_checks(client)
            except Exception:
                # Never let one bad round kill the checker forever.
                logger.exception("Checker round failed")
            await asyncio.sleep(settings.checker_tick_seconds)
