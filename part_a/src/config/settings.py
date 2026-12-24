"""Settings read from the environment."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Values that differ between deployments. A missing required value raises an error."""

    # Variables this class does not know are ignored, so one .env file can also serve compose.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
