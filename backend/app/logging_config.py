"""Set up logging once, so every part of the app prints in the same format:

    2026-11-18 23:05:12 WARNING app.services.checker: Monitor 'uwportal' is DOWN: ...

Each module does `logger = logging.getLogger(__name__)`, so the log line
shows where it came from. LOG_LEVEL in .env controls how much is shown.
"""

import logging


def setup_logging(level: str) -> None:
    logging.basicConfig(
        level=level.upper(),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    # httpx logs every single request at INFO: far too noisy for a monitor.
    logging.getLogger("httpx").setLevel(logging.WARNING)
