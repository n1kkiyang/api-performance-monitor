"""Shapes of data going IN to and OUT of the API.

models.py  = how data is STORED in the database.
schemas.py = what the API ACCEPTS and RETURNS (and validates).
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


# ---------- Monitors ----------

class MonitorCreate(BaseModel):
    """What the user sends to create a monitor. No id or created_at:
    the database decides those."""

    name: str = Field(min_length=1, max_length=100)
    url: HttpUrl  # rejects things like "not-a-url" automatically
    method: Literal["GET", "HEAD"] = "GET"
    interval_seconds: int = Field(default=60, ge=10, le=3600)  # 10s to 1h


class MonitorUpdate(BaseModel):
    """What the user sends to change a monitor. Every field is optional:
    only the fields included in the request are changed."""

    name: str | None = Field(default=None, min_length=1, max_length=100)
    url: HttpUrl | None = None
    method: Literal["GET", "HEAD"] | None = None
    interval_seconds: int | None = Field(default=None, ge=10, le=3600)
    is_active: bool | None = None  # false = paused, true = running


class MonitorRead(BaseModel):
    """What the API sends back about a monitor."""

    # Lets Pydantic read values straight off a SQLAlchemy Monitor object.
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    url: str
    method: str
    interval_seconds: int
    is_active: bool
    created_at: datetime
    last_checked_at: datetime | None


# ---------- Check results ----------

class CheckResultRead(BaseModel):
    """What the API sends back about one check."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    monitor_id: int
    status_code: int | None
    response_time_ms: float | None
    is_success: bool
    error_message: str | None
    checked_at: datetime


# ---------- Statistics ----------

class MonitorStats(BaseModel):
    """Summary numbers for one monitor over a time window (e.g. last 24h)."""

    monitor_id: int
    period_hours: int
    total_checks: int
    successful_checks: int
    failed_checks: int
    # None when there are no checks yet (can't divide by zero).
    uptime_percent: float | None
    avg_response_time_ms: float | None
    min_response_time_ms: float | None
    max_response_time_ms: float | None
    # 95% of requests were at least this fast. Shows the "slow tail"
    # that an average hides.
    p95_response_time_ms: float | None
    last_checked_at: datetime | None
    # Did the most recent check succeed? None = never checked yet.
    last_is_success: bool | None


# ---------- Time series (for charts) ----------

class TimeBucket(BaseModel):
    """All checks that happened in one time slot, e.g. 10:15-10:30."""

    bucket_start: datetime
    checks: int  # 0 = no data in this slot (e.g. the server was off)
    failures: int
    avg_response_time_ms: float | None
    p95_response_time_ms: float | None
    max_response_time_ms: float | None


class TimeSeries(BaseModel):
    monitor_id: int
    period_hours: int
    bucket_seconds: int  # how long each slot is
    buckets: list[TimeBucket]  # oldest first, no slots skipped
