"""Tests for the background checker.

No real network: httpx.MockTransport lets us decide what each "request"
returns (a 200, a 500, a timeout...), so tests are fast and reliable.
"""

import asyncio
from datetime import datetime, timedelta, timezone

import httpx

from app.services.checker import check_one, find_due_monitors, save_results
from app.models import Monitor
from tests.conftest import make_monitor

MONITOR = {"id": 1, "url": "https://example.com/", "method": "GET"}


def run_check(handler):
    """Run check_one against a fake server whose behavior is `handler`."""

    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await check_one(client, MONITOR)

    return asyncio.run(go())


def test_check_success():
    result = run_check(lambda request: httpx.Response(200))
    assert result["is_success"] is True
    assert result["status_code"] == 200
    assert result["response_time_ms"] >= 0
    assert result["error_message"] is None


def test_check_server_error_counts_as_failure():
    result = run_check(lambda request: httpx.Response(503))
    assert result["is_success"] is False
    assert result["status_code"] == 503
    assert result["error_message"] == "HTTP 503"
    assert result["response_time_ms"] is not None  # it did answer


def test_check_redirect_status_counts_as_success():
    result = run_check(lambda request: httpx.Response(304))
    assert result["is_success"] is True


def test_check_connection_error():
    def refuse(request):
        raise httpx.ConnectError("connection refused")

    result = run_check(refuse)
    assert result["is_success"] is False
    assert result["status_code"] is None
    assert result["response_time_ms"] is None
    assert "ConnectError" in result["error_message"]


def test_check_timeout():
    def too_slow(request):
        raise httpx.ReadTimeout("timed out")

    result = run_check(too_slow)
    assert result["is_success"] is False
    assert result["error_message"].startswith("Timed out")


def test_check_uses_the_monitor_method():
    seen = {}

    def record(request):
        seen["method"] = request.method
        return httpx.Response(200)

    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(record)) as client:
            await check_one(client, {**MONITOR, "method": "HEAD"})

    asyncio.run(go())
    assert seen["method"] == "HEAD"


def test_find_due_monitors(db):
    now = datetime.now(timezone.utc)
    never = make_monitor(db, name="never checked")
    recent = make_monitor(
        db, name="checked recently", interval_seconds=60,
        last_checked_at=now - timedelta(seconds=10),
    )
    stale = make_monitor(
        db, name="checked long ago", interval_seconds=60,
        last_checked_at=now - timedelta(seconds=120),
    )
    paused = make_monitor(db, name="paused", is_active=False)

    due_ids = {m["id"] for m in find_due_monitors()}
    assert due_ids == {never.id, stale.id}
    assert recent.id not in due_ids
    assert paused.id not in due_ids


def test_save_results(client, db):
    monitor = make_monitor(db)
    result = run_check(lambda request: httpx.Response(200))
    result["monitor_id"] = monitor.id
    save_results([result])

    saved = client.get(f"/api/monitors/{monitor.id}/results").json()
    assert len(saved) == 1
    assert saved[0]["status_code"] == 200


def test_save_results_updates_last_checked_at(db):
    monitor = make_monitor(db)
    assert monitor.last_checked_at is None

    result = run_check(lambda request: httpx.Response(200))
    result["monitor_id"] = monitor.id
    save_results([result])

    db.expire_all()  # forget cached values, re-read from the database
    assert db.get(Monitor, monitor.id).last_checked_at == result["checked_at"]
    # ...so it's no longer due
    assert monitor.id not in {m["id"] for m in find_due_monitors()}
