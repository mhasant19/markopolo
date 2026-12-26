"""Sends 50 messages at the same moment, and checks that nothing is done twice.

    uv run python -m evaluation.load_test

30 messages are different and 20 are exact copies, over all three brands. Then two approvers
decide about the same refund at once, and the worker pays every approved refund. The models are
stand-ins that take one second, so the test measures the service and costs nothing.

It writes `evaluation/reports/load_test.md`, and ends with an error when a check fails.
"""

import asyncio
import random
import sys
import tempfile
import time
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from statistics import mean, quantiles
from typing import Any

import httpx
from sqlalchemy import Engine, select

from evaluation.child_processes import (
    ADMIN_PASSWORD,
    APP_URL,
    MOCK_MODELS,
    WEBHOOK_KEY,
    read_provider_refunds,
    run_app,
    run_model_mock,
    run_payment_mock,
)
from evaluation.refund_checks import find_payment_problems, read_refunds, wait_until_settled
from evaluation.reset_database import (
    TENANTS,
    connect_to_test_database,
    open_session,
    reset_test_database,
)
from src.modules.conversations.infrastructure.conversations_models import Action
from tests.fixtures.row_builders import build_order

REPORT_FILE = Path(__file__).parent / "reports" / "load_test.md"

_EVENT_COUNT = 30
_COPY_COUNT = 20

# What a message asks, and the status its order needs for that.
_MESSAGES = (
    ("where is {order_id}?", "shipped"),
    ("please cancel {order_id}", "placed"),
    ("I want a refund for {order_id}", "delivered"),
)


@dataclass
class LoadTestResult:
    latencies: list[float]
    status_codes: Counter[int]
    # What was checked, and what was wrong with it. Nothing wrong is an empty list.
    checks: dict[str, list[str]] = field(default_factory=dict)

    @property
    def has_failed(self) -> bool:
        return any(self.checks.values())


async def run_load_test(engine: Engine) -> LoadTestResult:
    events = _build_events()
    _store_orders(engine, events)
    messages = events + random.sample(events, _COPY_COUNT)
    random.shuffle(messages)

    async with httpx.AsyncClient(base_url=APP_URL, timeout=60) as client:
        answers = await asyncio.gather(*(_send(client, message) for message in messages))
        result = LoadTestResult(
            latencies=[seconds for _, seconds in answers],
            status_codes=Counter(response.status_code for response, _ in answers),
        )
        replies = [response.json() for response, _ in answers if response.status_code == 200]

        result.checks["Every message is answered"] = [
            f"status {code}, {count} times"
            for code, count in result.status_codes.items()
            if code != 200
        ]
        result.checks["A copy gets the same reply as its original"] = _find_reply_problems(replies)
        result.checks["Each event has one action"] = _find_action_problems(engine)
        result.checks["Two approvals at once: one succeeds, one gets 409"] = await _approve_refunds(
            client, engine
        )

    wait_until_settled(engine)
    result.checks["No order is refunded twice, and every approved refund is paid"] = (
        find_payment_problems(read_refunds(engine), read_provider_refunds())
    )

    return result


def _build_events() -> list[dict[str, Any]]:
    """Build one message for each of 30 customers, spread over the brands and the requests."""

    events = []

    for number in range(_EVENT_COUNT):
        text, _ = _MESSAGES[number // len(TENANTS) % len(_MESSAGES)]

        events.append(
            {
                "event_id": f"load-{number}",
                "tenant": TENANTS[number % len(TENANTS)],
                "from": f"+88017110070{number:02}",
                "seq": 1,
                "sent_at": datetime.now(UTC).isoformat(),
                "text": text.format(order_id=f"ORD-{7000 + number}"),
            }
        )

    return events


def _store_orders(engine: Engine, events: list[dict[str, Any]]) -> None:
    for number, event in enumerate(events):
        _, status = _MESSAGES[number // len(TENANTS) % len(_MESSAGES)]

        with open_session(engine, event["tenant"]) as session:
            session.add(
                build_order(order_id=f"ORD-{7000 + number}", phone=event["from"], status=status)
            )
            session.commit()


async def _send(client: httpx.AsyncClient, event: dict) -> tuple[httpx.Response, float]:
    started_at = time.monotonic()
    response = await client.post("/webhook", json=event, headers={"X-Webhook-Key": WEBHOOK_KEY})

    return response, time.monotonic() - started_at


def _find_reply_problems(replies: list[dict[str, Any]]) -> list[str]:
    texts_by_event: dict[str, set[str]] = {}

    for reply in replies:
        texts_by_event.setdefault(reply["event_id"], set()).add(reply["reply"])

    problems = [
        f"{event} got two replies" for event, texts in texts_by_event.items() if len(texts) > 1
    ]
    duplicate_count = sum(reply["duplicate"] for reply in replies)

    if duplicate_count != _COPY_COUNT:
        problems.append(f"{duplicate_count} replies are marked as duplicates, not {_COPY_COUNT}")

    return problems


def _find_action_problems(engine: Engine) -> list[str]:
    actions_per_event: Counter[str] = Counter()

    for tenant in TENANTS:
        with open_session(engine, tenant) as session:
            actions_per_event.update(session.scalars(select(Action.event_id)))

    return [
        f"load-{number} has {actions_per_event[f'load-{number}']} actions"
        for number in range(_EVENT_COUNT)
        if actions_per_event[f"load-{number}"] != 1
    ]


async def _approve_refunds(client: httpx.AsyncClient, engine: Engine) -> list[str]:
    """Approve every waiting refund, each by two people at the same moment."""

    waiting = [
        (tenant, refund)
        for tenant, refund in read_refunds(engine)
        if refund.status == "pending_approval"
    ]
    problems = [] if waiting else ["no refund was waiting for approval"]

    for tenant, refund in waiting:
        responses = await asyncio.gather(
            *(
                client.post(
                    f"/admin/{tenant}/refunds/{refund.id}/approve", auth=(name, ADMIN_PASSWORD)
                )
                for name in ("Rahim", "Karim")
            )
        )
        status_codes = sorted(response.status_code for response in responses)

        if status_codes != [204, 409]:
            problems.append(f"{tenant} {refund.order_id} gave {status_codes}")

    return problems


def _write_report(result: LoadTestResult) -> None:
    errors = sum(count for code, count in result.status_codes.items() if code != 200)
    checks = "\n".join(
        f"| {name} | {'FAILED: ' + '; '.join(problems) if problems else 'passed'} |"
        for name, problems in result.checks.items()
    )
    REPORT_FILE.parent.mkdir(exist_ok=True)
    REPORT_FILE.write_text(
        f"""\
# Load test

Written by `uv run python -m evaluation.load_test` on {datetime.now(UTC):%Y-%m-%d %H:%M} UTC.
The models are stand-ins that take one second per call. A message needs one or two rounds of calls.

| Measure | Value |
| --- | --- |
| Messages sent at the same moment | {len(result.latencies)} ({_COPY_COUNT} are copies) |
| Errors | {errors} |
| Average latency | {mean(result.latencies):.2f} s |
| 95th percentile latency | {quantiles(result.latencies, n=20)[-1]:.2f} s |

| Check | Result |
| --- | --- |
{checks}
"""
    )


@contextmanager
def _run_service(engine: Engine) -> Iterator[None]:
    log_folder = Path(tempfile.mkdtemp(prefix="load-test-"))

    with (
        run_payment_mock(log_folder),
        run_model_mock(log_folder),
        run_app(engine.url, MOCK_MODELS, log_folder),
    ):
        yield


def main() -> None:
    engine = connect_to_test_database()
    reset_test_database(engine)

    with _run_service(engine):
        result = asyncio.run(run_load_test(engine))

    _write_report(result)
    print(REPORT_FILE.read_text())

    if result.has_failed:
        sys.exit("FAILED")


if __name__ == "__main__":
    main()
