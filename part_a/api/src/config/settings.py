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

    # Four models, each with one job. Each has its own address and key, so any of them can
    # move to another provider with no code change.

    # Reads the customer's message and names the action.
    llm_primary_base_url: RequiredText
    llm_primary_model: RequiredText
    # The two policy judges. Each checks an action against the policy text.
    llm_policy_judge_1_base_url: RequiredText
    llm_policy_judge_1_model: RequiredText
    llm_policy_judge_2_base_url: RequiredText
    llm_policy_judge_2_model: RequiredText
    # Takes over when one of the three above is unavailable. A fallback at another provider
    # also covers an outage of the whole provider.
    llm_fallback_base_url: RequiredText
    llm_fallback_model: RequiredText

    # Lets a caller send customer messages.
    webhook_secret_key: RequiredSecret
    # Lets a person use the admin endpoints of every brand, which includes approving refunds.
    admin_password: RequiredSecret
    # Lets a person use the admin endpoints of one brand only. A JSON object from the name of
    # the brand to its password. A brand that is not named has no password of its own.
    brand_admin_passwords: dict[str, RequiredSecret] = {}
    # The same value several times when the models come from one provider.
    llm_primary_api_key: RequiredSecret
    llm_policy_judge_1_api_key: RequiredSecret
    llm_policy_judge_2_api_key: RequiredSecret
    llm_fallback_api_key: RequiredSecret

    @model_validator(mode="after")
    def _access_secrets_must_differ(self) -> Self:
        """With one shared value, whoever sends messages could also approve refunds, and one
        brand could read the data of another."""

        access_secrets = [
            self.webhook_secret_key,
            self.admin_password,
            *self.brand_admin_passwords.values(),
        ]

        if len({secret.get_secret_value() for secret in access_secrets}) < len(access_secrets):
            raise ValueError(
                "WEBHOOK_SECRET_KEY, ADMIN_PASSWORD and each password in BRAND_ADMIN_PASSWORDS "
                "must be different values"
            )

        return self

    @model_validator(mode="after")
    def _policy_answers_must_come_from_different_models(self) -> Self:
        """Two answers from one model tend to share a mistake, so they are not agreement.

        An action needs two policy answers that agree. They come from the two judges, or from
        one judge and the fallback standing in for the other. So all three must differ.
        """

        models_that_can_answer = {
            self.llm_policy_judge_1_model,
            self.llm_policy_judge_2_model,
            self.llm_fallback_model,
        }

        if len(models_that_can_answer) < 3:
            raise ValueError(
                "LLM_POLICY_JUDGE_1_MODEL, LLM_POLICY_JUDGE_2_MODEL and LLM_FALLBACK_MODEL "
                "must be three different models"
            )

        return self
