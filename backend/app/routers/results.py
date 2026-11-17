"""Endpoints for reading check results and statistics."""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import CheckResult
from app.routers.monitors import get_monitor_or_404
from app.schemas import CheckResultRead, MonitorStats

router = APIRouter(prefix="/monitors", tags=["results"])


def _round(value: float | None) -> float | None:
    return None if value is None else round(value, 2)


@router.get("/{monitor_id}/results", response_model=list[CheckResultRead])
def list_results(
    monitor_id: int,
    # Query(...) = a "?limit=50" in the URL, with a default and limits.
    limit: int = Query(50, ge=1, le=1000, description="How many results to return"),
    db: Session = Depends(get_db),
):
    """The most recent check results for one monitor, newest first."""
    get_monitor_or_404(db, monitor_id)
    return db.scalars(
        select(CheckResult)
        .where(CheckResult.monitor_id == monitor_id)
        .order_by(CheckResult.checked_at.desc())
        .limit(limit)
    ).all()


@router.get("/{monitor_id}/stats", response_model=MonitorStats)
def get_stats(
    monitor_id: int,
    hours: int = Query(24, ge=1, le=720, description="Look back this many hours"),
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
    last_is_success = db.scalar(
        select(CheckResult.is_success)
        .where(CheckResult.monitor_id == monitor_id)
        .order_by(CheckResult.checked_at.desc())
        .limit(1)
    )

    return MonitorStats(
        monitor_id=monitor_id,
        period_hours=hours,
        total_checks=row.total,
        successful_checks=row.ok,
        failed_checks=row.total - row.ok,
        uptime_percent=_round(row.ok / row.total * 100) if row.total else None,
        avg_response_time_ms=_round(row.avg),
        min_response_time_ms=_round(row.min),
        max_response_time_ms=_round(row.max),
        p95_response_time_ms=_round(row.p95),
        last_checked_at=row.last,
        last_is_success=last_is_success,
    )
