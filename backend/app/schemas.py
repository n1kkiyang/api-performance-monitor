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
