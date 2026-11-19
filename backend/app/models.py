"""Database tables, described as Python classes.

Each class = one table. Each attribute = one column.
SQLAlchemy turns these into real PostgreSQL tables for us.
"""

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    false,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Every table class inherits from this, so SQLAlchemy can find them all."""


class Monitor(Base):
    """An API endpoint we want to watch."""

    __tablename__ = "monitors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    url: Mapped[str] = mapped_column(String(2048))
    method: Mapped[str] = mapped_column(String(10), default="GET")
    interval_seconds: Mapped[int] = mapped_column(Integer, default=60)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    # Success rules (both optional):
    #   expected_status_code  - only this status counts as success (e.g. 204);
    #                           None = any status below 400 is fine
    #   degraded_threshold_ms - a successful check slower than this is "degraded"
    expected_status_code: Mapped[int | None] = mapped_column(Integer)
    degraded_threshold_ms: Mapped[int | None] = mapped_column(Integer)
    # server_default: PostgreSQL itself fills in the current time.
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    # When the checker last checked this monitor (None = never).
    # Kept here so finding "due" monitors doesn't scan all results.
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # One monitor -> many results. Deleting a monitor deletes its results too.
    results: Mapped[list["CheckResult"]] = relationship(
        back_populates="monitor", cascade="all, delete-orphan"
    )


class CheckResult(Base):
    """What happened when we checked a monitor once."""

    __tablename__ = "check_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # Foreign key: this result belongs to the monitor with this id.
    monitor_id: Mapped[int] = mapped_column(
        ForeignKey("monitors.id", ondelete="CASCADE")
    )
    # "| None" means the column may be empty (NULL), e.g. when the
    # request timed out there is no status code or response time.
    status_code: Mapped[int | None] = mapped_column(Integer)
    response_time_ms: Mapped[float | None] = mapped_column(Float)
    is_success: Mapped[bool] = mapped_column(Boolean)
    # Successful but slower than the monitor's degraded_threshold_ms.
    is_degraded: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    # 1 = worked (or failed) on the first try, 2 = needed a retry.
    attempts: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    error_message: Mapped[str | None] = mapped_column(Text)
    checked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    monitor: Mapped[Monitor] = relationship(back_populates="results")

    # An index is like a book's index: it makes "results for monitor X,
    # newest first" fast even when the table has millions of rows.
    # The second one speeds up "all results older than X" (cleanup).
    __table_args__ = (
        Index("ix_check_results_monitor_time", "monitor_id", "checked_at"),
        Index("ix_check_results_checked_at", "checked_at"),
    )
