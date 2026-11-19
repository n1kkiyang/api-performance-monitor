"""Statistics for one or many monitors, computed inside PostgreSQL.

Used by both /api/monitors/{id}/stats (one monitor) and
/api/monitors/summary (every monitor at once, for the dashboard).
Having ONE function means both always calculate numbers the same way.
"""

from datetime import datetime, timedelta, timezone

from sqlalchemy import bindparam, func, select, text
from sqlalchemy.orm import Session

from app.models import CheckResult
from app.schemas import MonitorStats


# Longest window we allow: matches the 30-day data retention.
MAX_HOURS = 720


def round2(value: float | None) -> float | None:
    return None if value is None else round(value, 2)


# For each monitor, the single newest check: did it succeed, was it slow?
# LATERAL runs the small inner query once per monitor; thanks to the
# (monitor_id, checked_at) index each run reads just one row.
LATEST_SQL = text(
    """
    SELECT m.id AS monitor_id, latest.is_success, latest.is_degraded
    FROM monitors m
    LEFT JOIN LATERAL (
        SELECT r.is_success, r.is_degraded
        FROM check_results r
        WHERE r.monitor_id = m.id
        ORDER BY r.checked_at DESC
        LIMIT 1
    ) latest ON true
    WHERE m.id IN :ids
    """
).bindparams(bindparam("ids", expanding=True))


def compute_stats(db: Session, monitor_ids: list[int], hours: int) -> dict[int, MonitorStats]:
    """Stats over the last `hours` hours for each monitor id, in 2 queries total."""
    if not monitor_ids:
        return {}
    since = datetime.now(timezone.utc) - timedelta(hours=hours)

    # One query computes every number for every monitor (GROUP BY).
    rows = db.execute(
        select(
            CheckResult.monitor_id,
            func.count().label("total"),
            func.count().filter(CheckResult.is_success).label("ok"),
            func.count().filter(CheckResult.is_degraded).label("degraded"),
            func.avg(CheckResult.response_time_ms).label("avg"),
            func.min(CheckResult.response_time_ms).label("min"),
            func.max(CheckResult.response_time_ms).label("max"),
            func.percentile_cont(0.95).within_group(CheckResult.response_time_ms).label("p95"),
            func.max(CheckResult.checked_at).label("last"),
        )
        .where(CheckResult.monitor_id.in_(monitor_ids), CheckResult.checked_at >= since)
        .group_by(CheckResult.monitor_id)
    ).all()
    by_id = {row.monitor_id: row for row in rows}

    # Current status = the latest check ever (not limited to the time window).
    latest = {row.monitor_id: row for row in db.execute(LATEST_SQL, {"ids": monitor_ids})}

    stats = {}
    for monitor_id in monitor_ids:
        row = by_id.get(monitor_id)  # None = no checks in the window
        last = latest.get(monitor_id)
        total = row.total if row else 0
        ok = row.ok if row else 0
        stats[monitor_id] = MonitorStats(
            monitor_id=monitor_id,
            period_hours=hours,
            total_checks=total,
            successful_checks=ok,
            failed_checks=total - ok,
            degraded_checks=row.degraded if row else 0,
            uptime_percent=round2(ok / total * 100) if total else None,
            avg_response_time_ms=round2(row.avg) if row else None,
            min_response_time_ms=round2(row.min) if row else None,
            max_response_time_ms=round2(row.max) if row else None,
            p95_response_time_ms=round2(row.p95) if row else None,
            last_checked_at=row.last if row else None,
            last_is_success=last.is_success if last else None,
            last_is_degraded=last.is_degraded if last else None,
        )
    return stats
