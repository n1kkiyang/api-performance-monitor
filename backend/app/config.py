from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Read values from the .env file (and environment variables).
    model_config = SettingsConfigDict(env_file=".env")

    # No default on purpose: the app should fail loudly if this is missing.
    database_url: str

    # How often the checker wakes up to look for monitors that are due.
    checker_tick_seconds: int = 5
    # Give up on a request that takes longer than this.
    request_timeout_seconds: float = 10.0


# One shared settings object the rest of the app imports.
settings = Settings()
