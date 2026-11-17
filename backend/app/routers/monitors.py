"""Endpoints for managing monitors: create, list, get one, delete."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Monitor
from app.schemas import MonitorCreate, MonitorRead

# prefix: every path below starts with /monitors.
# tags: groups these endpoints together on the /docs page.
router = APIRouter(prefix="/monitors", tags=["monitors"])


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
    monitor = Monitor(
        name=data.name,
        url=str(data.url),  # HttpUrl is a special type; the database wants text
        method=data.method,
        interval_seconds=data.interval_seconds,
    )
    db.add(monitor)      # stage the new row
    db.commit()          # actually save it to PostgreSQL
    db.refresh(monitor)  # reload it to get the id and created_at the database set
    return monitor       # response_model turns this into JSON


@router.get("", response_model=list[MonitorRead])
def list_monitors(db: Session = Depends(get_db)):
    return db.scalars(select(Monitor).order_by(Monitor.id)).all()


@router.get("/{monitor_id}", response_model=MonitorRead)
def get_monitor(monitor_id: int, db: Session = Depends(get_db)):
    return get_monitor_or_404(db, monitor_id)


@router.delete("/{monitor_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_monitor(monitor_id: int, db: Session = Depends(get_db)):
    monitor = get_monitor_or_404(db, monitor_id)
    db.delete(monitor)  # its check results are deleted too (cascade)
    db.commit()
    # 204 = "done, nothing to send back", so no return value.
