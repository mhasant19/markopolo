"""Settings read from the environment."""

from typing import Annotated, Self

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

RequiredText = Annotated[str, Field(min_length=1)]
RequiredSecret = Annotated[SecretStr, Field(min_length=1)]


class DatabaseSettings(BaseSettings):
    """The part of the settings that migrations and operator commands need.

    It is separate so that migrating a database never requires the secrets of the web app.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        # Variables this class does not know are ignored, so one .env file can also serve compose.
        extra="ignore",
        # A validation error would otherwise print the values it was given, secrets included.
        hide_input_in_errors=True,
    )

    database_url: RequiredText


class Settings(DatabaseSettings):
    """Everything the web app needs. A missing or empty value stops the app from starting."""

    payments_base_url: RequiredText

    # The fallback is asked when the primary does not answer. Each model has its own address and
    # key, because a fallback at another provider also covers an outage of the whole provider.
    llm_primary_base_url: RequiredText
    llm_primary_model: RequiredText
    llm_fallback_base_url: RequiredText
    llm_fallback_model: RequiredText

    # Lets a caller send customer messages.
    webhook_secret_key: RequiredSecret
    # Lets a person use the admin endpoints, which includes approving refunds.
    admin_password: RequiredSecret
    # The same value twice when both models come from one provider.
    llm_primary_api_key: RequiredSecret
    llm_fallback_api_key: RequiredSecret

    @model_validator(mode="after")
    def _access_secrets_must_differ(self) -> Self:
        """With one shared value, whoever sends messages could also approve refunds."""

        if self.webhook_secret_key == self.admin_password:
            raise ValueError("WEBHOOK_SECRET_KEY and ADMIN_PASSWORD must be different values")

        return self
