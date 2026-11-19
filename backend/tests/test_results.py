"""Tests for /api/monitors/{id}/results and /api/monitors/{id}/stats."""

from datetime import timedelta

import pytest

from tests.conftest import add_result, make_monitor


def test_results_newest_first_and_limited(client, db):
    monitor = make_monitor(db)
    add_result(db, monitor.id, ms=300, ago=timedelta(minutes=3))
    add_result(db, monitor.id, ms=200, ago=timedelta(minutes=2))
    add_result(db, monitor.id, ms=100, ago=timedelta(minutes=1))

    results = client.get(f"/api/monitors/{monitor.id}/results?limit=2").json()
    assert [r["response_time_ms"] for r in results] == [100, 200]


def test_results_only_for_that_monitor(client, db):
    mine = make_monitor(db)
    other = make_monitor(db)
    add_result(db, mine.id)
    add_result(db, other.id)
    results = client.get(f"/api/monitors/{mine.id}/results").json()
    assert {r["monitor_id"] for r in results} == {mine.id}


@pytest.mark.parametrize("limit", [0, 1001])
def test_results_limit_out_of_range(client, db, limit):
    monitor = make_monitor(db)
    assert client.get(f"/api/monitors/{monitor.id}/results?limit={limit}").status_code == 422


def test_results_missing_monitor_returns_404(client):
    assert client.get("/api/monitors/9999/results").status_code == 404


def test_stats_with_no_checks(client, db):
    monitor = make_monitor(db)
    stats = client.get(f"/api/monitors/{monitor.id}/stats").json()
    assert stats["total_checks"] == 0
    assert stats["uptime_percent"] is None  # no division by zero
    assert stats["avg_response_time_ms"] is None
    assert stats["last_is_success"] is None


def test_stats_calculations(client, db):
    monitor = make_monitor(db)
    for ms in (100, 200, 300):
        add_result(db, monitor.id, ms=ms, ago=timedelta(minutes=10))
    add_result(db, monitor.id, ok=False, ms=400, status=500, ago=timedelta(minutes=1))

    stats = client.get(f"/api/monitors/{monitor.id}/stats").json()
    assert stats["total_checks"] == 4
    assert stats["successful_checks"] == 3
    assert stats["failed_checks"] == 1
    assert stats["uptime_percent"] == 75.0
    assert stats["avg_response_time_ms"] == 250.0
    assert stats["min_response_time_ms"] == 100.0
    assert stats["max_response_time_ms"] == 400.0
    # p95 of [100, 200, 300, 400] with linear interpolation = 385
    assert stats["p95_response_time_ms"] == 385.0
    assert stats["last_is_success"] is False  # the newest check failed


def test_stats_ignore_checks_outside_the_window(client, db):
    monitor = make_monitor(db)
    add_result(db, monitor.id, ok=False, ago=timedelta(hours=30))  # outside 24h
    add_result(db, monitor.id, ok=True, ago=timedelta(hours=1))

    stats = client.get(f"/api/monitors/{monitor.id}/stats?hours=24").json()
    assert stats["total_checks"] == 1
    assert stats["uptime_percent"] == 100.0

    wider = client.get(f"/api/monitors/{monitor.id}/stats?hours=48").json()
    assert wider["total_checks"] == 2
