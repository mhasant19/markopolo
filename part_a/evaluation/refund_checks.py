"""Compares the refunds of the app with what the payment provider really paid."""

import time
from collections import Counter

from sqlalchemy import Engine, select

from evaluation.reset_database import TENANTS, open_session
from src.modules.refunds.infrastructure.refunds_models import Refund

_LONGEST_WAIT_SECONDS = 420


def read_refunds(engine: Engine) -> list[tuple[str, Refund]]:
    refunds = []

    for tenant in TENANTS:
        with open_session(engine, tenant) as session:
            refunds += [(tenant, refund) for refund in session.scalars(select(Refund))]

    return refunds


def wait_until_settled(engine: Engine) -> None:
    deadline = time.monotonic() + _LONGEST_WAIT_SECONDS

    while any(refund.status in ("approved", "sending") for _, refund in read_refunds(engine)):
        if time.monotonic() > deadline:
            raise TimeoutError("Some refunds were never settled")

        time.sleep(1)


def find_payment_problems(refunds: list[tuple[str, Refund]], paid: list[dict]) -> list[str]:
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
