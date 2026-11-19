"""Endpoints for managing monitors: create, list, get one, update, delete."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Monitor
from app.schemas import MonitorCreate, MonitorRead, MonitorSummary, MonitorUpdate
from app.services.stats import MAX_HOURS, compute_stats
from app.services.url_safety import blocked_reason_for_url

# prefix: every path below starts with /monitors.
# tags: groups these endpoints together on the /docs page.
router = APIRouter(prefix="/monitors", tags=["monitors"])


def reject_private_target(url: str) -> None:
    """Refuse URLs pointing at this machine or a private network (SSRF)."""
    reason = blocked_reason_for_url(url)
    if reason:
        raise HTTPException(
            status_code=422,
            detail=f"This URL is not allowed: {reason}. "
            "Set ALLOW_PRIVATE_TARGETS=true to monitor local services.",
        )


def get_monitor_or_404(db: Session, monitor_id: int) -> Monitor:
    """Look up a monitor by id, or stop with a 404 "Not Found" error."""
    monitor = db.get(Monitor, monitor_id)
    if monitor is None:
        raise HTTPException(status_code=404, detail="Monitor not found")
    return monitor


@router.post("", response_model=MonitorRead, status_code=status.HTTP_201_CREATED)
def create_monitor(data: MonitorCreate, db: Session = Depends(get_db)):
    # By the time we get here, FastAPI has already validated `data`
    # against MonitorCreate. Bad input never reaches this line.
    reject_private_target(str(data.url))
    monitor = Monitor(
        name=data.name,
        url=str(data.url),  # HttpUrl is a special type; the database wants text
        method=data.method,
        interval_seconds=data.interval_seconds,
        expected_status_code=data.expected_status_code,
        degraded_threshold_ms=data.degraded_threshold_ms,
    )
    db.add(monitor)      # stage the new row
    db.commit()          # actually save it to PostgreSQL
    db.refresh(monitor)  # reload it to get the id and created_at the database set
    return monitor       # response_model turns this into JSON


@router.get("", response_model=list[MonitorRead])
def list_monitors(db: Session = Depends(get_db)):
    return db.scalars(select(Monitor).order_by(Monitor.id)).all()


# Must be declared BEFORE "/{monitor_id}": routes are matched in order, and
# "/monitors/summary" would otherwise be read as a monitor with id "summary".
@router.get("/summary", response_model=list[MonitorSummary])
def monitors_summary(
    hours: int = Query(24, ge=1, le=MAX_HOURS, description="Stats window in hours"),
    db: Session = Depends(get_db),
):
    """Every monitor with its stats, in one request (used by the dashboard).
    Before this, the dashboard sent 1 + N requests for N monitors."""
    monitors = db.scalars(select(Monitor).order_by(Monitor.id)).all()
    stats = compute_stats(db, [m.id for m in monitors], hours)
    return [MonitorSummary(monitor=m, stats=stats[m.id]) for m in monitors]


@router.get("/{monitor_id}", response_model=MonitorRead)
def get_monitor(monitor_id: int, db: Session = Depends(get_db)):
    return get_monitor_or_404(db, monitor_id)


@router.patch("/{monitor_id}", response_model=MonitorRead)
def update_monitor(monitor_id: int, data: MonitorUpdate, db: Session = Depends(get_db)):
    """Change some fields of a monitor. Its check history is kept."""
    monitor = get_monitor_or_404(db, monitor_id)
    changes = data.model_dump(exclude_unset=True)  # only fields the client sent
    # "null" means "clear this rule" for the optional rules, but these
    # fields can never be empty, so a null for them is simply ignored.
    for field in ("name", "url", "method", "interval_seconds", "is_active"):
        if changes.get(field, ...) is None:
            del changes[field]
    if "url" in changes:
        changes["url"] = str(changes["url"])
        reject_private_target(changes["url"])
    for field, value in changes.items():
        setattr(monitor, field, value)
    db.commit()
    db.refresh(monitor)
    return monitor


@router.delete("/{monitor_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_monitor(monitor_id: int, db: Session = Depends(get_db)):
    monitor = get_monitor_or_404(db, monitor_id)
    db.delete(monitor)  # its check results are deleted too (cascade)
    db.commit()
    # 204 = "done, nothing to send back", so no return value.
