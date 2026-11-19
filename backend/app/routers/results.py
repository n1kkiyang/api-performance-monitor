"""Endpoints for reading check results, statistics, and chart data."""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import CheckResult
from app.routers.monitors import get_monitor_or_404
from app.schemas import CheckResultRead, MonitorStats, TimeBucket, TimeSeries

router = APIRouter(prefix="/monitors", tags=["results"])

# Longest window we allow: matches the 30-day data retention.
MAX_HOURS = 720

# "Nice" bucket sizes to choose from, in seconds (1 min ... 1 day).
BUCKET_SIZES = [60, 300, 900, 1800, 3600, 7200, 21600, 43200, 86400]
# Aim for at most this many points on a chart: enough detail, still fast.
TARGET_BUCKETS = 120


def _round(value: float | None) -> float | None:
    return None if value is None else round(value, 2)


def choose_bucket_seconds(hours: int) -> int:
    """Pick the smallest nice bucket size that keeps the chart <= TARGET_BUCKETS points.
    e.g. 1h -> 1 min (60 points), 24h -> 15 min (96 points), 7d -> 2h (84 points)."""
    for size in BUCKET_SIZES:
        if hours * 3600 / size <= TARGET_BUCKETS:
            return size
    return BUCKET_SIZES[-1]


@router.get("/{monitor_id}/results", response_model=list[CheckResultRead])
def list_results(
    monitor_id: int,
    # Query(...) = a "?limit=50" in the URL, with a default and limits.
    limit: int = Query(50, ge=1, le=1000, description="How many results to return"),
    since: datetime | None = Query(None, description="Only results at or after this time"),
    until: datetime | None = Query(None, description="Only results before this time"),
    db: Session = Depends(get_db),
):
    """Check results for one monitor, newest first, optionally within a time range."""
    get_monitor_or_404(db, monitor_id)
    if since and until and since >= until:
        raise HTTPException(status_code=422, detail="'since' must be before 'until'")

    query = select(CheckResult).where(CheckResult.monitor_id == monitor_id)
    if since:
        query = query.where(CheckResult.checked_at >= since)
    if until:
        query = query.where(CheckResult.checked_at < until)
    return db.scalars(query.order_by(CheckResult.checked_at.desc()).limit(limit)).all()


@router.get("/{monitor_id}/stats", response_model=MonitorStats)
def get_stats(
    monitor_id: int,
    hours: int = Query(24, ge=1, le=MAX_HOURS, description="Look back this many hours"),
    db: Session = Depends(get_db),
):
    """Summary statistics for one monitor over the last `hours` hours."""
    get_monitor_or_404(db, monitor_id)
    since = datetime.now(timezone.utc) - timedelta(hours=hours)

    # One query computes every number at once, inside PostgreSQL.
    # That's much faster than loading thousands of rows into Python.
    row = db.execute(
        select(
            func.count().label("total"),
            func.count().filter(CheckResult.is_success).label("ok"),
            func.count().filter(CheckResult.is_degraded).label("degraded"),
            func.avg(CheckResult.response_time_ms).label("avg"),
            func.min(CheckResult.response_time_ms).label("min"),
            func.max(CheckResult.response_time_ms).label("max"),
            func.percentile_cont(0.95)
            .within_group(CheckResult.response_time_ms)
            .label("p95"),
            func.max(CheckResult.checked_at).label("last"),
        ).where(
            CheckResult.monitor_id == monitor_id,
            CheckResult.checked_at >= since,
        )
    ).one()

    # Current status = the latest check ever (not limited to the time window).
    latest = db.execute(
        select(CheckResult.is_success, CheckResult.is_degraded)
        .where(CheckResult.monitor_id == monitor_id)
        .order_by(CheckResult.checked_at.desc())
        .limit(1)
    ).first()

    return MonitorStats(
        monitor_id=monitor_id,
        period_hours=hours,
        total_checks=row.total,
        successful_checks=row.ok,
        failed_checks=row.total - row.ok,
        degraded_checks=row.degraded,
        uptime_percent=_round(row.ok / row.total * 100) if row.total else None,
        avg_response_time_ms=_round(row.avg),
        min_response_time_ms=_round(row.min),
        max_response_time_ms=_round(row.max),
        p95_response_time_ms=_round(row.p95),
        last_checked_at=row.last,
        last_is_success=latest.is_success if latest else None,
        last_is_degraded=latest.is_degraded if latest else None,
    )


# Raw SQL here because it uses two PostgreSQL features that are clearer
# written out than built with Python:
#   generate_series - makes one row per time slot, even slots with no checks,
#                     so gaps (e.g. server off) show up as empty slots
#   date_bin        - rounds a time down to the start of its slot
TIMESERIES_SQL = text(
    """
    WITH slots AS (
        SELECT generate_series(
            date_bin(:step, :start, TIMESTAMPTZ '2000-01-01 00:00:00+00'),
            date_bin(:step, :end,   TIMESTAMPTZ '2000-01-01 00:00:00+00'),
            :step
        ) AS bucket_start
    )
    SELECT
        s.bucket_start,
        count(r.id)                                            AS checks,
        count(r.id) FILTER (WHERE NOT r.is_success)            AS failures,
        count(r.id) FILTER (WHERE r.is_degraded)               AS degraded,
        avg(r.response_time_ms)                                AS avg_ms,
        percentile_cont(0.95) WITHIN GROUP (ORDER BY r.response_time_ms) AS p95_ms,
        max(r.response_time_ms)                                AS max_ms
    FROM slots s
    LEFT JOIN check_results r
        ON  r.monitor_id = :monitor_id
        AND r.checked_at >= s.bucket_start
        AND r.checked_at <  s.bucket_start + :step
    GROUP BY s.bucket_start
    ORDER BY s.bucket_start
    """
)


@router.get("/{monitor_id}/timeseries", response_model=TimeSeries)
def get_timeseries(
    monitor_id: int,
    hours: int = Query(24, ge=1, le=MAX_HOURS, description="Look back this many hours"),
    db: Session = Depends(get_db),
):
    """Chart data: checks grouped into equal time slots (buckets).

    Instead of sending thousands of raw results, PostgreSQL summarizes each
    slot (average, p95, failures), so a 7-day chart is as fast as a 1-hour one.
    """
    get_monitor_or_404(db, monitor_id)
    bucket_seconds = choose_bucket_seconds(hours)
    end = datetime.now(timezone.utc)
    rows = db.execute(
        TIMESERIES_SQL,
        {
            "step": timedelta(seconds=bucket_seconds),
            "start": end - timedelta(hours=hours),
            "end": end,
            "monitor_id": monitor_id,
        },
    ).all()

    return TimeSeries(
        monitor_id=monitor_id,
        period_hours=hours,
        bucket_seconds=bucket_seconds,
        buckets=[
            TimeBucket(
                bucket_start=row.bucket_start,
                checks=row.checks,
                failures=row.failures,
                degraded=row.degraded,
                avg_response_time_ms=_round(row.avg_ms),
                p95_response_time_ms=_round(row.p95_ms),
                max_response_time_ms=_round(row.max_ms),
            )
            for row in rows
        ],
    )
