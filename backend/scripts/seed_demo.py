"""Fill a DEMO database with a week of realistic, made-up monitoring history.

Useful to try the dashboard right away, and for screenshots that don't
show your real monitors. Run it with:

    make demo-db          (from the project folder)

It only ever touches a database whose name ends in "_demo".
"""

import math
import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

# Let "python scripts/seed_demo.py" import the app package.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import insert, text  # noqa: E402

from app.database import engine  # noqa: E402
from app.migrate import run_migrations  # noqa: E402
from app.models import CheckResult, Monitor  # noqa: E402

DAYS = 7
random.seed(42)  # same "random" data every time, so screenshots are repeatable

# name, url, interval (s), typical latency (ms), slow threshold (ms)
DEMO_MONITORS = [
    ("Payments API", "https://api.github.com", 300, 180, None),
    ("Product Catalog", "https://jsonplaceholder.typicode.com/posts/1", 120, 120, 400),
    ("Marketing Site", "https://example.com", 120, 260, None),
    ("Search Service", "https://httpbin.org/get", 120, 340, 600),
]


def latency(base: float, when: datetime) -> float:
    """Slower during the (UTC) daytime peak, plus random noise and rare spikes."""
    daily = 1 + 0.35 * math.sin((when.hour - 8) / 24 * 2 * math.pi)
    noisy = base * daily * random.lognormvariate(0, 0.18)
    if random.random() < 0.01:
        noisy *= random.uniform(3, 6)  # a rare spike
    return round(noisy, 2)


def build_results(monitor_id: int, index: int, interval: int, base: float, slow: int | None, now):
    rows = []
    t = now - timedelta(days=DAYS)
    # Monitor #3 has a 90-minute outage two days ago; #4 a slow afternoon.
    outage = (now - timedelta(days=2, hours=3), now - timedelta(days=2, hours=1, minutes=30))
    slow_spell = (now - timedelta(days=4, hours=6), now - timedelta(days=4, hours=3))
    while t < now:
        ms = latency(base, t)
        if index == 3 and slow_spell[0] <= t < slow_spell[1]:
            ms *= 2.2
        row = {
            "monitor_id": monitor_id,
            "checked_at": t,
            "status_code": 200,
            "response_time_ms": ms,
            "is_success": True,
            "is_degraded": slow is not None and ms > slow,
            "attempts": 1,
            "error_message": None,
        }
        if index == 2 and outage[0] <= t < outage[1]:
            row.update(status_code=503, is_success=False, is_degraded=False,
                       attempts=2, error_message="HTTP 503")
        elif random.random() < 0.004:  # an occasional network blip
            row.update(status_code=None, response_time_ms=None, is_success=False,
                       is_degraded=False, attempts=2,
                       error_message="Timed out after 10s")
        elif random.random() < 0.01:  # failed once, fine on the retry
            row["attempts"] = 2
        rows.append(row)
        t += timedelta(seconds=interval)
    return rows


def main() -> None:
    database = engine.url.database or ""
    if not database.endswith("_demo"):
        sys.exit(f"Refusing to seed '{database}': the database name must end in '_demo'.")

    run_migrations()
    now = datetime.now(timezone.utc).replace(microsecond=0)
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE check_results, monitors RESTART IDENTITY CASCADE"))
        total = 0
        for index, (name, url, interval, base, slow) in enumerate(DEMO_MONITORS):
            monitor_id = conn.execute(
                insert(Monitor).returning(Monitor.id),
                {"name": name, "url": url, "method": "GET", "interval_seconds": interval,
                 "is_active": True, "degraded_threshold_ms": slow, "last_checked_at": now,
                 "created_at": now - timedelta(days=DAYS)},
            ).scalar_one()
            rows = build_results(monitor_id, index, interval, base, slow, now)
            conn.execute(insert(CheckResult), rows)
            total += len(rows)
    print(f"Seeded '{database}': {len(DEMO_MONITORS)} monitors, {total} check results.")


if __name__ == "__main__":
    main()
