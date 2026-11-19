"""Tests for /api/monitors/{id}/results and /api/monitors/{id}/stats."""

from datetime import datetime, timedelta, timezone

import pytest

from app.routers.results import choose_bucket_seconds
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


# ---------- Time-range filters on /results ----------


def test_results_since_and_until(client, db):
    monitor = make_monitor(db)
    add_result(db, monitor.id, ms=1, ago=timedelta(hours=5))
    add_result(db, monitor.id, ms=2, ago=timedelta(hours=3))
    add_result(db, monitor.id, ms=3, ago=timedelta(hours=1))

    now = datetime.now(timezone.utc)
    url = f"/api/monitors/{monitor.id}/results"
    since = (now - timedelta(hours=4)).isoformat()
    until = (now - timedelta(hours=2)).isoformat()

    def times(params):
        return [r["response_time_ms"] for r in client.get(url, params=params).json()]

    assert times({"since": since}) == [3, 2]
    assert times({"until": until}) == [2, 1]
    assert times({"since": since, "until": until}) == [2]


def test_results_since_after_until_is_rejected(client, db):
    monitor = make_monitor(db)
    now = datetime.now(timezone.utc)
    response = client.get(
        f"/api/monitors/{monitor.id}/results",
        params={"since": now.isoformat(), "until": (now - timedelta(hours=1)).isoformat()},
    )
    assert response.status_code == 422


# ---------- /timeseries (chart data) ----------


@pytest.mark.parametrize(
    "hours, expected",
    [(1, 60), (6, 300), (24, 900), (48, 1800), (168, 7200), (720, 21600)],
)
def test_choose_bucket_seconds(hours, expected):
    assert choose_bucket_seconds(hours) == expected
    assert hours * 3600 / expected <= 120  # never more than ~120 points


def test_timeseries_covers_the_whole_window_with_no_gaps(client, db):
    monitor = make_monitor(db)
    body = client.get(f"/api/monitors/{monitor.id}/timeseries?hours=24").json()
    assert body["bucket_seconds"] == 900
    buckets = body["buckets"]
    # 24h / 15min = 96 slots, plus 1 for the partly-finished current slot
    assert len(buckets) == 97
    starts = [datetime.fromisoformat(b["bucket_start"]) for b in buckets]
    assert all(b - a == timedelta(minutes=15) for a, b in zip(starts, starts[1:]))
    # No data at all -> every slot is empty
    assert all(b["checks"] == 0 and b["avg_response_time_ms"] is None for b in buckets)


def test_timeseries_aggregates_each_slot(client, db):
    monitor = make_monitor(db)
    other = make_monitor(db)
    # Two checks ~3 hours ago in the same 15-minute slot, one of them failed
    slot_time = datetime.now(timezone.utc) - timedelta(hours=3)
    slot_start = slot_time.replace(minute=slot_time.minute // 15 * 15, second=0, microsecond=0)
    for ok, ms in ((True, 100.0), (False, 300.0)):
        add_result(db, monitor.id, ok=ok, ms=ms, status=200 if ok else 500,
                   ago=datetime.now(timezone.utc) - (slot_start + timedelta(minutes=1)))
    add_result(db, other.id, ms=9999.0, ago=timedelta(hours=3))  # must be ignored

    buckets = client.get(f"/api/monitors/{monitor.id}/timeseries?hours=24").json()["buckets"]
    filled = [b for b in buckets if b["checks"] > 0]
    assert len(filled) == 1
    slot = filled[0]
    assert datetime.fromisoformat(slot["bucket_start"]) == slot_start
    assert slot["checks"] == 2
    assert slot["failures"] == 1
    assert slot["avg_response_time_ms"] == 200.0
    assert slot["max_response_time_ms"] == 300.0
    assert slot["p95_response_time_ms"] == 290.0  # 100 + 0.95 * (300 - 100)


def test_timeseries_validation(client, db):
    monitor = make_monitor(db)
    assert client.get(f"/api/monitors/{monitor.id}/timeseries?hours=0").status_code == 422
    assert client.get(f"/api/monitors/{monitor.id}/timeseries?hours=721").status_code == 422
    assert client.get("/api/monitors/9999/timeseries").status_code == 404


# ---------- Degraded (slow) checks in stats and timeseries ----------


def test_stats_count_degraded_checks(client, db):
    monitor = make_monitor(db)
    add_result(db, monitor.id, ago=timedelta(minutes=3))
    add_result(db, monitor.id, degraded=True, ms=900, ago=timedelta(minutes=2))
    add_result(db, monitor.id, ok=False, status=500, ago=timedelta(minutes=1))
    add_result(db, monitor.id, degraded=True, ms=950)

    stats = client.get(f"/api/monitors/{monitor.id}/stats").json()
    assert stats["degraded_checks"] == 2
    # Slow but working still counts as "up" for uptime.
    assert stats["successful_checks"] == 3
    assert stats["uptime_percent"] == 75.0
    assert stats["last_is_success"] is True
    assert stats["last_is_degraded"] is True


def test_stats_last_is_degraded_none_without_checks(client, db):
    monitor = make_monitor(db)
    assert client.get(f"/api/monitors/{monitor.id}/stats").json()["last_is_degraded"] is None


def test_timeseries_counts_degraded(client, db):
    monitor = make_monitor(db)
    add_result(db, monitor.id, degraded=True, ago=timedelta(hours=2))
    buckets = client.get(f"/api/monitors/{monitor.id}/timeseries").json()["buckets"]
    assert sum(b["degraded"] for b in buckets) == 1


def test_results_include_degraded_and_attempts(client, db):
    monitor = make_monitor(db)
    add_result(db, monitor.id, degraded=True)
    (result,) = client.get(f"/api/monitors/{monitor.id}/results").json()
    assert result["is_degraded"] is True
    assert result["attempts"] == 1
