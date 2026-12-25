"""Kills the app again and again while it pays refunds, and checks that none is paid twice.

    uv run python -m evaluation.kill_test                          kills the app 20 times
    uv run python -m evaluation.kill_test --kills 0 --refunds 30   only pays, without kills

It ends with an error when an order was refunded twice, or when the app and the provider do not
agree about what was paid.
"""

import random
import sys
import tempfile
import time
from argparse import ArgumentParser
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import Engine, select

from evaluation.child_processes import (
    UNAVAILABLE_MODELS,
    read_provider_refunds,
    run_app,
    run_payment_mock,
)
from evaluation.reset_database import (
    TENANTS,
    connect_to_test_database,
    open_session,
    reset_test_database,
)
from src.modules.refunds.infrastructure.refunds_models import Refund
from tests.fixtures.row_builders import build_order, build_refund

_LONGEST_WAIT_SECONDS = 420


def run_kill_test(refund_count: int, kill_count: int) -> list[str]:
    """Run the test and return what went wrong, which should be nothing."""

    engine = connect_to_test_database()
    reset_test_database(engine)
    log_folder = Path(tempfile.mkdtemp(prefix="kill-test-"))

    with (
        run_payment_mock(log_folder),
        run_app(engine.url, UNAVAILABLE_MODELS, log_folder) as app,
    ):
        _store_approved_refunds(engine, refund_count)

        for _ in range(kill_count):
            time.sleep(random.uniform(0, 3))
            app.kill()
            app.start()

        _wait_until_settled(engine)
        problems = _find_problems(_read_refunds(engine), read_provider_refunds())

    statuses = Counter(refund.status for _, refund in _read_refunds(engine))
    attempts = sum(refund.attempts for _, refund in _read_refunds(engine))
    print(f"{refund_count} refunds, {kill_count} kills, {attempts} payment attempts")
    print("Final statuses: " + ", ".join(f"{count} {name}" for name, count in statuses.items()))

    return problems


def _store_approved_refunds(engine: Engine, refund_count: int) -> None:
    """Spread the refunds over the tenants. The order ids repeat between them on purpose."""

    for number in range(refund_count):
        tenant, order_id = TENANTS[number % 3], f"ORD-{5000 + number // 3}"

        with open_session(engine, tenant) as session:
            session.add(build_order(order_id=order_id))
            session.flush()
            session.add(
                build_refund(
                    order_id=order_id,
                    status="approved",
                    idempotency_key=f"refund:{tenant}:{order_id}",
                    next_attempt_at=datetime.now(UTC),
                )
            )
            session.commit()


def _read_refunds(engine: Engine) -> list[tuple[str, Refund]]:
    refunds = []

    for tenant in TENANTS:
        with open_session(engine, tenant) as session:
            refunds += [(tenant, refund) for refund in session.scalars(select(Refund))]

    return refunds


def _wait_until_settled(engine: Engine) -> None:
    deadline = time.monotonic() + _LONGEST_WAIT_SECONDS

    while any(refund.status in ("approved", "sending") for _, refund in _read_refunds(engine)):
        if time.monotonic() > deadline:
            raise TimeoutError("Some refunds were never settled")

        time.sleep(1)


def _find_problems(refunds: list[tuple[str, Refund]], paid: list[dict]) -> list[str]:
    times_paid = Counter((payment["tenant"], payment["order_id"]) for payment in paid)
    problems = [f"{order} was refunded {n} times" for order, n in times_paid.items() if n > 1]

    for tenant, refund in refunds:
        is_paid = (tenant, refund.order_id) in times_paid

        if is_paid != (refund.status == "succeeded"):
            problems.append(
                f"{tenant} {refund.order_id} is {refund.status}, "
                f"and the provider {'paid' if is_paid else 'did not pay'} it"
            )

    return problems


def main() -> None:
    parser = ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--refunds", type=int, default=20)
    parser.add_argument("--kills", type=int, default=20)
    arguments = parser.parse_args()

    problems = run_kill_test(arguments.refunds, arguments.kills)

    if problems:
        sys.exit("FAILED\n" + "\n".join(problems))

    print("PASSED: no order was refunded twice, and the app and the provider agree")


if __name__ == "__main__":
    main()
