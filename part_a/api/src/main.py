"""Entry point of the web app: `uv run uvicorn src.main:app`."""

from src.bootstrap.application import create_application
from src.config.settings import Settings
from src.shared.infrastructure.logging.application_logger import configure_logging

settings = Settings()

configure_logging(
    secret_values=[
        settings.webhook_secret_key.get_secret_value(),
        settings.admin_password.get_secret_value(),
        *(password.get_secret_value() for password in settings.brand_admin_passwords.values()),
        settings.llm_primary_api_key.get_secret_value(),
        settings.llm_policy_judge_1_api_key.get_secret_value(),
        settings.llm_policy_judge_2_api_key.get_secret_value(),
        settings.llm_fallback_api_key.get_secret_value(),
    ]
)

app = create_application(settings)
