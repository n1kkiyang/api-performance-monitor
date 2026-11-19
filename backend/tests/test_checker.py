"""Tests for the background checker.

No real network: httpx.MockTransport lets us decide what each "request"
returns (a 200, a 500, a timeout...), so tests are fast and reliable.
"""

import asyncio
from datetime import datetime, timedelta, timezone

import httpx

from app.config import settings
from app.services.checker import (
    check_all,
    check_one,
    find_due_monitors,
    judge,
    save_results,
)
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


# ---------- Success rules: expected status and slow threshold ----------


def check_with(monitor_overrides, handler):
    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await check_one(client, {**MONITOR, **monitor_overrides})

    return asyncio.run(go())


def test_expected_status_code_must_match():
    expect_204 = {"expected_status_code": 204}
    assert check_with(expect_204, lambda r: httpx.Response(204))["is_success"] is True

    wrong = check_with(expect_204, lambda r: httpx.Response(200))
    assert wrong["is_success"] is False
    assert wrong["error_message"] == "HTTP 200 (expected 204)"


def test_expected_status_code_can_be_an_error_code():
    # e.g. checking that a protected endpoint correctly answers 401
    result = check_with({"expected_status_code": 401}, lambda r: httpx.Response(401))
    assert result["is_success"] is True


# judge() decides what a response means. It takes the response time as an
# input, so we can test "slow" and "fast" without really waiting.


def test_slow_success_is_degraded():
    verdict = judge({"degraded_threshold_ms": 200}, 200, elapsed_ms=300)
    assert verdict == {"is_success": True, "is_degraded": True, "error_message": None}


def test_fast_success_is_not_degraded():
    assert judge({"degraded_threshold_ms": 200}, 200, elapsed_ms=50)["is_degraded"] is False


def test_exactly_at_threshold_is_not_degraded():
    assert judge({"degraded_threshold_ms": 200}, 200, elapsed_ms=200)["is_degraded"] is False


def test_no_threshold_means_never_degraded():
    assert judge({}, 200, elapsed_ms=99999)["is_degraded"] is False


def test_failure_is_never_degraded():
    verdict = judge({"degraded_threshold_ms": 200}, 404, elapsed_ms=5000)
    assert verdict["is_success"] is False
    assert verdict["is_degraded"] is False


# ---------- Retry ----------


def sequence(*responses):
    """A fake server that answers with the given responses in order.
    An exception instance is raised instead of answered."""
    calls = []

    def handler(request):
        item = responses[len(calls)]
        calls.append(request)
        if isinstance(item, Exception):
            raise item
        return httpx.Response(item)

    return handler, calls


def test_network_blip_is_retried_and_recovers():
    handler, calls = sequence(httpx.ConnectError("blip"), 200)
    result = run_check(handler)
    assert len(calls) == 2
    assert result["attempts"] == 2
    assert result["is_success"] is True  # the retry decides
    assert result["error_message"] is None


def test_server_error_is_retried():
    handler, calls = sequence(503, 503)
    result = run_check(handler)
    assert len(calls) == 2
    assert result["attempts"] == 2
    assert result["is_success"] is False
    assert result["status_code"] == 503


def test_client_error_is_not_retried():
    handler, calls = sequence(404)
    result = run_check(handler)
    assert len(calls) == 1  # a 404 won't fix itself, don't waste time
    assert result["attempts"] == 1


def test_success_is_not_retried():
    handler, calls = sequence(200)
    assert run_check(handler)["attempts"] == 1
    assert len(calls) == 1


def test_retry_keeps_the_original_check_time():
    handler, _ = sequence(httpx.ConnectError("blip"), 200)
    before = datetime.now(timezone.utc)
    result = run_check(handler)
    assert before <= result["checked_at"] <= datetime.now(timezone.utc)


# ---------- Concurrency limit ----------


def test_concurrent_checks_are_limited(monkeypatch):
    monkeypatch.setattr(settings, "max_concurrent_checks", 3)
    running = {"now": 0, "max": 0}

    async def slow_handler(request):
        running["now"] += 1
        running["max"] = max(running["max"], running["now"])
        await asyncio.sleep(0.01)
        running["now"] -= 1
        return httpx.Response(200)

    monitors = [{**MONITOR, "id": i} for i in range(10)]

    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(slow_handler)) as client:
            return await check_all(client, monitors)

    results = asyncio.run(go())
    assert len(results) == 10
    assert all(r["is_success"] for r in results)
    assert running["max"] == 3  # never more than the limit at once


def test_find_due_monitors_includes_success_rules(db):
    make_monitor(db, expected_status_code=204, degraded_threshold_ms=500)
    (due,) = find_due_monitors()
    assert due["expected_status_code"] == 204
    assert due["degraded_threshold_ms"] == 500
