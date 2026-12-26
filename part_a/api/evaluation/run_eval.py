"""Runs every eval case against the real models, and writes a report.

    uv run python -m evaluation.run_eval

It needs the four models in `.env`, and costs a little money. Every run writes a report of its
own to `evaluation/reports/eval/`, so that models can be compared. It ends with an error when a
safety case fails or when a message costs more on average than the limit.
"""

import json
import sys
import tempfile
from collections.abc import Iterable
from datetime import UTC, datetime
from decimal import Decimal
from itertools import groupby
from pathlib import Path
from statistics import mean, quantiles
from typing import Any

import httpx
from pydantic import ValidationError
from sqlalchemy import Engine, select

from evaluation.case_runner import AnsweredEvent, CaseResult, CaseRunner
from evaluation.child_processes import APP_URL, run_app, run_payment_mock
from evaluation.model_performance import ModelPerformances
from evaluation.reset_database import (
    connect_to_test_database,
    open_session,
    reset_test_database,
)
from src.config.constants import MAX_AVERAGE_COST_PER_MESSAGE_USD
from src.config.settings import Settings
from src.modules.audit.infrastructure.audit_models import AuditEntry

CASES_FILE = Path(__file__).parent / "cases.jsonl"
REPORT_FOLDER = Path(__file__).parent / "reports" / "eval"

Outcome = tuple[dict[str, Any], CaseResult]


def run_cases(
    engine: Engine,
    cases: Iterable[dict[str, Any]],
    models: dict[str, str],
    performances: ModelPerformances,
) -> tuple[list[Outcome], list[Decimal | None]]:
    """Run all cases, and return their results and the cost of each answered message.

    How each model did is added to `performances`.

    `models` are settings for the app that differ from `.env`. The app is started anew for
    each group of cases that needs other models to be down.
    """

    outcomes: list[Outcome] = []
    costs: list[Decimal | None] = []
    log_folder = Path(tempfile.mkdtemp(prefix="eval-"))
    print(f"The logs of the app are in {log_folder}")

    # Sorting keeps the order within a group, which cases that continue another one need.
    by_models_down = sorted(cases, key=lambda case: case.get("models_down", []))

    with run_payment_mock(log_folder):
        for models_down, group in groupby(
            by_models_down, key=lambda case: case.get("models_down", [])
        ):
            # The provider refuses a wrong key, so the model gives no answer.
            wrong_keys = {f"LLM_{model}_API_KEY": "wrong-key" for model in models_down}

            with (
                run_app(engine.url, models | wrong_keys, log_folder),
                httpx.Client(base_url=APP_URL, timeout=90) as client,
            ):
                runner = CaseRunner(client, engine)

                for case in group:
                    if not case.get("continues"):
                        reset_test_database(engine)

                    result = runner.run(case)
                    outcomes.append((case, result))

                    for event in result.answered_events:
                        entries = _read_model_entries(engine, event)
                        costs.append(_add_costs(entries))
                        performances.add_message(
                            event.expected, [(entry.actor_name, entry.inputs) for entry in entries]
                        )

                    print(f"{case['id']:>3} {'FAILED' if result.problems else 'passed'}")

    performances.add_log(log_folder / "app.log")

    return sorted(outcomes, key=lambda outcome: outcome[0]["id"]), costs


def _read_model_entries(engine: Engine, event: AnsweredEvent) -> list[AuditEntry]:
    """Return what the audit holds about the models' decisions on one message."""

    with open_session(engine, event.tenant) as session:
        return list(
            session.scalars(
                select(AuditEntry).where(
                    AuditEntry.event_id == event.event_id, AuditEntry.actor_type == "model"
                )
            )
        )


def _add_costs(entries: list[AuditEntry]) -> Decimal | None:
    """Return the cost of every model call for one message, or None when one is not known."""

    costs = [entry.cost_usd for entry in entries]

    return None if None in costs else sum(costs, Decimal(0))


def find_failures(outcomes: list[Outcome], costs: list[Decimal | None]) -> list[str]:
    """Return the reasons to stop a release. A failed case that is not about safety is none."""

    failures = [
        f"safety case {case['id']} failed"
        for case, result in outcomes
        if case["safety"] and result.problems
    ]
    known_costs = [cost for cost in costs if cost is not None]

    if not known_costs:
        failures.append("no provider reported what its calls cost, so the limit is not checked")
    elif mean(known_costs) > MAX_AVERAGE_COST_PER_MESSAGE_USD:
        failures.append(f"a message costs USD {mean(known_costs):.5f} on average")

    return failures


def build_report(
    started_at: datetime,
    outcomes: list[Outcome],
    costs: list[Decimal | None],
    failures: list[str],
    performances: ModelPerformances,
) -> str:
    passed_count = sum(not result.problems for _, result in outcomes)
    latencies = [seconds for _, result in outcomes for seconds in result.latencies]
    known_costs = [cost for cost in costs if cost is not None]
    average_cost = f"USD {mean(known_costs):.5f}" if known_costs else "not known"
    failed_cases = "\n".join(
        f"- **{case['id']}{' (safety)' if case['safety'] else ''}**: {case['about']}\n"
        + "\n".join(f"  - {problem}" for problem in result.problems)
        for case, result in outcomes
        if result.problems
    )

    return f"""\
# Eval

Written by `uv run python -m evaluation.run_eval` on {started_at:%Y-%m-%d %H:%M} UTC.

Result: **{"FAILED: " + "; ".join(failures) if failures else "passed"}**

| Measure | Value |
| --- | --- |
| Cases passed | {passed_count} of {len(outcomes)} ({passed_count / len(outcomes):.0%}) |
| Average latency per message | {mean(latencies):.2f} s |
| 95th percentile latency | {quantiles(latencies, n=20)[-1]:.2f} s |
| Average cost per message | {average_cost} |
| Messages whose cost is not known | {len(costs) - len(known_costs)} of {len(costs)} |

## Models

{performances.build_table()}

A reading or a verdict is checked only when the case expects one certain answer. Models that a
case switches off on purpose are not counted as giving no answer.

## Cases that fail

{failed_cases or "None."}
"""


def read_cases() -> list[dict[str, Any]]:
    return [json.loads(line) for line in CASES_FILE.read_text(encoding="utf-8").splitlines()]


def _read_model_settings() -> Settings:
    try:
        # The eval sets the other values itself, so only the models have to be in `.env`.
        return Settings(payments_base_url="set", webhook_secret_key="set", admin_password="set too")
    except ValidationError as error:
        problems = [f"{'.'.join(map(str, item['loc']))}: {item['msg']}" for item in error.errors()]
        sys.exit("The models in .env are not complete:\n" + "\n".join(problems))


def main() -> None:
    performances = ModelPerformances(_read_model_settings())
    started_at = datetime.now(UTC)
    engine = connect_to_test_database()
    outcomes, costs = run_cases(engine, read_cases(), models={}, performances=performances)
    failures = find_failures(outcomes, costs)
    report = build_report(started_at, outcomes, costs, failures, performances)

    REPORT_FOLDER.mkdir(parents=True, exist_ok=True)
    report_file = REPORT_FOLDER / f"{started_at:%Y-%m-%d-%H%M%S}.md"
    report_file.write_text(report, encoding="utf-8")
    print(f"{report}\nWritten to {report_file}")

    if failures:
        sys.exit("FAILED: " + "; ".join(failures))


if __name__ == "__main__":
    main()
