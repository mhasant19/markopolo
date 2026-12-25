"""Measures how each model did in an eval, from the log of the app and from the audit.

What is right is taken from what the cases expect, so only some answers can be checked:

- The reader's, when the case names the language or the action of the message.
- A judge's, when the case expects the action to be carried out or refused. When it expects a
  human to decide, more than one verdict can be right.
"""

import json
from collections.abc import Iterable
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from statistics import mean
from typing import Any

from src.config.settings import Settings
from src.modules.conversations.domain.conversation_words import ActionType
from src.modules.policies.domain.policy_words import JudgeVerdict

_RIGHT_VERDICTS = {
    # A brand whose policy is silent does not forbid the action.
    "executed": {JudgeVerdict.ALLOWED, JudgeVerdict.NOT_COVERED},
    "refused": {JudgeVerdict.REFUSED},
}


@dataclass
class ModelPerformance:
    readings: list[bool] = field(default_factory=list)
    verdicts: list[bool] = field(default_factory=list)
    unavailable_count: int = 0
    unusable_count: int = 0
    latencies_ms: list[int] = field(default_factory=list)
    costs: list[Decimal] = field(default_factory=list)


class ModelPerformances:
    """Collects the performance of every model of one eval."""

    def __init__(self, settings: Settings) -> None:
        self._model_by_role = {
            "Reader": settings.llm_primary_model,
            "Policy judge 1": settings.llm_policy_judge_1_model,
            "Policy judge 2": settings.llm_policy_judge_2_model,
            "Fallback": settings.llm_fallback_model,
        }
        self._by_model = {model: ModelPerformance() for model in self._model_by_role.values()}

    def add_message(
        self, expected: dict[str, Any], decisions: Iterable[tuple[str, dict[str, Any]]]
    ) -> None:
        """Check what the models said about one message.

        `decisions` are the audit entries of the message: who decided, and from which inputs.
        """

        for actor_name, inputs in decisions:
            reader = self._by_model.get(actor_name.split(",")[0])

            if "intent" in inputs and reader and expected.keys() & {"language", "action_type"}:
                reader.readings.append(_is_reading_right(expected, inputs["intent"]))

            # A list names several outcomes that are good enough, so no verdict is the right one.
            outcome = expected.get("outcome")
            right_verdicts = _RIGHT_VERDICTS.get(outcome) if isinstance(outcome, str) else None

            if right_verdicts:
                for judge in inputs.get("judges", []):
                    self._by_model[judge["model"]].verdicts.append(
                        judge["verdict"] in right_verdicts
                    )

    def add_log(self, log_file: Path) -> None:
        """Read the calls of every model from the log of the app."""

        for line in log_file.read_text(encoding="utf-8").splitlines():
            try:
                entry = json.loads(line)
            except ValueError:
                continue

            performance = self._by_model.get(entry.get("model"))

            # A wrong key is how a case makes a model unavailable. That is not its own failure.
            if performance is None or entry.get("reason") == "status 401":
                continue

            if entry["message"] == "The model answered":
                performance.latencies_ms.append(entry["latency_ms"])

                if entry["cost_usd"] is not None:
                    performance.costs.append(Decimal(entry["cost_usd"]))
            elif entry["message"] == "The model is unavailable":
                performance.unavailable_count += 1
            elif entry["message"].endswith("reply cannot be used"):
                performance.unusable_count += 1

    def build_table(self) -> str:
        rows = [self._build_row(model, found) for model, found in self._by_model.items()]

        return "\n".join(
            [
                "| Model | Roles | Messages read right | Verdicts right | No answer "
                "| Unusable answers | Answers | Average latency | Total cost |",
                "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
                *rows,
            ]
        )

    def _build_row(self, model: str, found: ModelPerformance) -> str:
        roles = ", ".join(role for role, name in self._model_by_role.items() if name == model)
        latencies = found.latencies_ms
        cells = [
            model,
            roles,
            _count_right(found.readings),
            _count_right(found.verdicts),
            str(found.unavailable_count),
            str(found.unusable_count),
            str(len(latencies)),
            f"{mean(latencies) / 1000:.2f} s" if latencies else "-",
            f"USD {sum(found.costs):.5f}" if found.costs else "-",
        ]

        return f"| {' | '.join(cells)} |"


def _is_reading_right(expected: dict[str, Any], intent: dict[str, Any]) -> bool:
    # A question about the policy causes no action.
    action_type = intent["intent"] if intent["intent"] in set(ActionType) else None

    return (
        expected.get("language", intent["language"]) == intent["language"]
        and expected.get("action_type", action_type) == action_type
    )


def _count_right(answers: list[bool]) -> str:
    return f"{sum(answers)} of {len(answers)}" if answers else "none checked"
