"""Creates the intent reader from the settings."""

import httpx

from src.config.settings import Settings
from src.modules.agent.infrastructure.fallback_intent_reader import FallbackIntentReader
from src.modules.agent.infrastructure.model_reader import ModelReader
from src.shared.infrastructure.language_models.chat_client import ChatClient


def create_intent_reader(
    settings: Settings, http_client: httpx.AsyncClient
) -> FallbackIntentReader:
    return FallbackIntentReader(
        primary=ModelReader(
            ChatClient(
                http_client=http_client,
                base_url=settings.llm_primary_base_url,
                model_name=settings.llm_primary_model,
                api_key=settings.llm_primary_api_key,
            )
        ),
        fallback=ModelReader(
            ChatClient(
                http_client=http_client,
                base_url=settings.llm_fallback_base_url,
                model_name=settings.llm_fallback_model,
                api_key=settings.llm_fallback_api_key,
            )
        ),
    )
