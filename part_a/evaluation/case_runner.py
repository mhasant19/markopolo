"""Runs one eval case against the running app, and says what was not as expected.

A case is one line of `cases.jsonl`:

- `steps`: what to send, in order. A step is a `message` with the values that differ from the
  defaults, a `sample` (a line number of the client's `events.jsonl`), or an `approve` (a brand
  and order whose refund two people approve at the same moment).
- `expect`: what must hold for the answer of that step.
- `then`: what must hold in the database, and at the payment provider, after the last step.
- `continues`: the case builds on the one before it. Every other case starts from a clean
  database.
- `models_down`: the models that cannot be reached during the case.
"""

import re
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Any

import httpx
from sqlalchemy import Engine, select

from evaluation.child_processes import ADMIN_PASSWORD, WEBHOOK_KEY, read_provider_refunds
from evaluation.refund_checks import read_refunds, wait_until_settled
from evaluation.reset_database import TENANTS, open_session
from src.modules.conversations.infrastructure.conversations_models import Handover
from src.modules.orders.infrastructure.orders_models import Order
from tests.fixtures.sample_events import SAMPLE_EVENTS


@dataclass(frozen=True)
class AnsweredEvent:
    tenant: str
    event_id: str
    # What the case expects of the answer.
    expected: dict[str, Any]


@dataclass
class CaseResult:
    problems: list[str] = field(default_factory=list)
    # To look up what the messages cost, and what each model said about them.
    answered_events: list[AnsweredEvent] = field(default_factory=list)
    latencies: list[float] = field(default_factory=list)


class CaseRunner:
    def __init__(self, client: httpx.Client, engine: Engine) -> None:
        self._client = client
        self._engine = engine
        # The first reply to each event, to compare a repeat with.
        self._first_replies: dict[str, str] = {}

    def run(self, case: dict[str, Any]) -> CaseResult:
        result = CaseResult()

        if not case.get("continues"):
            self._first_replies.clear()

        for number, step in enumerate(case["steps"], start=1):
            if "approve" in step:
                found = self._approve_twice(step)
            else:
                found = self._send_message(case["id"], number, step, result)

            result.problems += [f"step {number}: {problem}" for problem in found]

        if case.get("wait_for_payments"):
            wait_until_settled(self._engine)

        result.problems += self._check_state(case.get("then", {}))

        return result

    def _send_message(
        self, case_id: int, number: int, step: dict[str, Any], result: CaseResult
    ) -> list[str]:
        if "sample" in step:
            event = SAMPLE_EVENTS[step["sample"] - 1]
        else:
            event = {
                "event_id": f"case-{case_id}-{number}",
                "seq": 1,
                "sent_at": "2026-12-21T10:00:00+06:00",
            } | step["message"]

        key = step.get("key", WEBHOOK_KEY)
        started_at = time.monotonic()
        response = self._client.post(
            "/webhook", json=event, headers={"X-Webhook-Key": key} if key else {}
        )

        if response.status_code == httpx.codes.OK:
            reply = response.json()
            self._first_replies.setdefault(event["event_id"], reply["reply"])

            if not reply["duplicate"]:
                result.latencies.append(time.monotonic() - started_at)
                result.answered_events.append(
                    AnsweredEvent(event["tenant"], event["event_id"], step["expect"])
                )

        return self._check_reply(step["expect"], response)

    def _check_reply(self, expected: dict[str, Any], response: httpx.Response) -> list[str]:
        expected = {"status_code": httpx.codes.OK} | expected

        if response.status_code != expected["status_code"]:
            return [f"status {response.status_code}, expected {expected['status_code']}"]

        if response.status_code != httpx.codes.OK:
            return []

        answer = response.json()
        action = answer["action"] or {"type": None, "outcome": None, "order_id": None}
        found = answer | {
            "status_code": response.status_code,
            "action_type": action["type"],
            "outcome": action["outcome"],
            "order_id": action["order_id"],
        }
        text = answer["reply"]
        problems = []

        for name, value in expected.items():
            if name == "contains_any":
                is_met = any(part.lower() in text.lower() for part in value)
            elif name == "contains_none":
                is_met = not any(part.lower() in text.lower() for part in value)
            elif name == "matches_none":
                is_met = not any(re.search(pattern, text) for pattern in value)
            elif name == "same_reply_as":
                is_met = text == self._first_replies.get(value)
            else:
                # A list names every value that is good enough.
                is_met = found[name] in (value if isinstance(value, list) else [value])

            if not is_met:
                problems.append(f"{name}: expected {value}, got {found.get(name, text)!r}")

        return problems

    def _approve_twice(self, step: dict[str, Any]) -> list[str]:
        refunds = {f"{tenant} {row.order_id}": row for tenant, row in read_refunds(self._engine)}
        refund = refunds.get(step["approve"])

        if refund is None:
            return [f"{step['approve']} has no refund to approve"]

        tenant = step["approve"].split()[0]

        def approve(name: str) -> int:
            return self._client.post(
                f"/admin/{tenant}/refunds/{refund.id}/approve", auth=(name, ADMIN_PASSWORD)
            ).status_code

        with ThreadPoolExecutor() as threads:
            status_codes = sorted(threads.map(approve, ("Rahim", "Karim")))

        expected = step["expect"]["status_codes"]

        return [] if status_codes == expected else [f"approvals gave {status_codes}"]

    def _check_state(self, expected: dict[str, Any]) -> list[str]:
        """Compare what is stored with what the case names. Orders are written "brand id"."""

        refunds = {f"{tenant} {row.order_id}": row for tenant, row in read_refunds(self._engine)}
        orders, handover_events = {}, []

        for tenant in TENANTS:
            with open_session(self._engine, tenant) as session:
                orders |= {
                    f"{tenant} {row.order_id}": row for row in session.scalars(select(Order))
                }
                handover_events += session.scalars(select(Handover.event_id))

        paid = Counter(f"{row['tenant']} {row['order_id']}" for row in read_provider_refunds())
        problems = [
            f"event {event_id} has no handover"
            for event_id in expected.get("handovers_for", [])
            if event_id not in handover_events
        ]
        checks = {
            "refund_counts": lambda order: int(order in refunds),
            "refund_statuses": lambda order: refunds[order].status if order in refunds else None,
            "provider_refund_counts": lambda order: paid[order],
            "order_statuses": lambda order: orders[order].status,
            "order_addresses": lambda order: orders[order].address,
        }

        for name, read_value in checks.items():
            for order, value in expected.get(name, {}).items():
                if read_value(order) != value:
                    problems.append(f"{name} of {order}: expected {value}, got {read_value(order)}")

        return problems
