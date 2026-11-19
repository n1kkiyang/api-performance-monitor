from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# The project's root folder (two levels above this file: app/ -> backend/ -> root).
PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    # Read values from the .env file (and environment variables).
    # On Render there is no .env file; values come from environment variables.
    model_config = SettingsConfigDict(env_file=".env")

    # No default on purpose: the app should fail loudly if this is missing.
    database_url: str

    # How often the checker wakes up to look for monitors that are due.
    checker_tick_seconds: int = 5
    # Give up on a request that takes longer than this.
    request_timeout_seconds: float = 10.0
    # At most this many checks run at the same time (protects your network
    # and computer if you add many monitors).
    max_concurrent_checks: int = 20
    # Wait this long before retrying a check that failed with a network
    # error, timeout, or 5xx, so one blip doesn't count as "Down".
    retry_delay_seconds: float = 2.0
    # Security: refuse to monitor private/internal addresses (localhost,
    # 192.168.x.x, ...). Set to true only to monitor something on your own
    # machine or network. See app/services/url_safety.py.
    allow_private_targets: bool = False

    # How much detail to log: DEBUG, INFO, WARNING, ERROR.
    log_level: str = "INFO"

    # Check results older than this many days are deleted automatically.
    retention_days: int = 30
    # How often the cleanup runs (3600 seconds = once an hour).
    cleanup_interval_seconds: int = 3600

    # Login for the dashboard. If no password is set (e.g. on your own
    # computer), the login is turned off. ALWAYS set one when deployed.
    dashboard_username: str = "admin"
    dashboard_password: str | None = None

    # Where the built React app lives (created by "npm run build").
    frontend_dist: Path = PROJECT_ROOT / "frontend" / "dist"

    @field_validator("database_url")
    @classmethod
    def use_psycopg_driver(cls, url: str) -> str:
        # Cloud providers hand out URLs like "postgres://..." or
        # "postgresql://...". SQLAlchemy needs to be told which driver to
        # use, so we rewrite the start to "postgresql+psycopg://".
        for prefix in ("postgres://", "postgresql://"):
            if url.startswith(prefix):
                return "postgresql+psycopg://" + url[len(prefix):]
        return url


# One shared settings object the rest of the app imports.
settings = Settings()
