"""Creates the policy judges from the settings."""

import httpx

from src.config.settings import Settings
from src.modules.policies.domain.policy_judge import PolicyJudges
from src.modules.policies.infrastructure.model_judge import ModelJudge
from src.shared.infrastructure.language_models.chat_client import ChatClient


def create_policy_judges(settings: Settings, http_client: httpx.AsyncClient) -> PolicyJudges:
    """Create one judge per model. The settings make sure the three models differ."""

    return PolicyJudges(
        judge_1=ModelJudge(
            ChatClient(
                http_client=http_client,
                base_url=settings.llm_policy_judge_1_base_url,
                model_name=settings.llm_policy_judge_1_model,
                api_key=settings.llm_policy_judge_1_api_key,
            )
        ),
        judge_2=ModelJudge(
            ChatClient(
                http_client=http_client,
                base_url=settings.llm_policy_judge_2_base_url,
                model_name=settings.llm_policy_judge_2_model,
                api_key=settings.llm_policy_judge_2_api_key,
            )
        ),
        fallback=ModelJudge(
            ChatClient(
                http_client=http_client,
                base_url=settings.llm_fallback_base_url,
                model_name=settings.llm_fallback_model,
                api_key=settings.llm_fallback_api_key,
            )
        ),
    )
