"""Says in an audit entry which judges decided, and what they based it on."""

from typing import Any

from src.config.constants import JUDGE_PROMPT_VERSION
from src.modules.policies.domain.policy_decision import PolicyDecision


def name_judges(decision: PolicyDecision) -> str:
    """Return both models and the prompt version, as the name of who decided."""

    first, second = decision.opinions

    return f"{first.model_name} + {second.model_name}, judge prompt {JUDGE_PROMPT_VERSION}"


def describe_decision(decision: PolicyDecision) -> dict[str, Any]:
    """Return each judge's verdict and quote, in a shape that can be stored as JSON."""

    return {
        "policy_outcome": decision.outcome,
        "policy_was_silent": decision.policy_was_silent,
        "judges": [
            {
                "model": opinion.model_name,
                "is_fallback": opinion.is_fallback,
                # Both are empty when the judge gave no usable answer.
                "verdict": opinion.answer.verdict if opinion.answer else None,
                "quote": opinion.answer.quote if opinion.answer else None,
            }
            for opinion in decision.opinions
        ],
    }
