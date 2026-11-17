from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Read values from the .env file (and environment variables).
    model_config = SettingsConfigDict(env_file=".env")

    # No default on purpose: the app should fail loudly if this is missing.
    database_url: str


# One shared settings object the rest of the app imports.
settings = Settings()
