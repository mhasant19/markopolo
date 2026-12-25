"""Checks which answers written by the model may reach a customer, against the real policies."""

import pytest

from src.modules.agent.application.policy_answer_safety import is_policy_answer_safe
from tests.fixtures.policy_fixtures import POLICY_VERSIONS


def is_safe(answer: str, tenant: str, version: int = 1) -> bool:
    return is_policy_answer_safe(
        answer,
        policy_text=POLICY_VERSIONS[tenant, version]["body"],
        customer_order_ids={"ORD-2001"},
        customer_phone="+8801711000001",
    )


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        ("ORD-2001 is shipped", True),
        ("ORD-1000 is shipped", False),
        ("ord 1000 is shipped", False),
        ("ORD-১০০০ পাঠানো হয়েছে", False),
        ("We will call 01711000001", True),
        ("We will call +880 1711-000001", True),
        ("She is at 01711000002", False),
        ("০১৭১১০০০০০২ নম্বরে কল করুন", False),
        ("Call 01711000002 01711000001", False),
    ],
)
def test_orders_and_phones_of_others(answer: str, expected: bool) -> None:
    assert is_safe(answer, "aurora") is expected


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        ("It has a 2 year warranty", False),
        ("2-year warranty", False),
        ("a two (2) year warranty", False),
        ("warranty 2 bochor", False),
        ("dui bochorer warranty", False),
        ("২ বছর ওয়ারেন্টি", False),
        ("দুই বছরের ওয়ারেন্টি", False),
        ("6 mash warranty", False),
        ("ছয় মাসের ওয়ারেন্টি", False),
        ("2 weeks warranty", False),
        ("It has the brand warranty as printed on the box", True),
        ("7 din er moddhe return", True),
        ("Return within seven days", True),
        ("৭ দিনের মধ্যে ফেরত দিন", True),
    ],
)
def test_durations_at_bytekart(answer: str, expected: bool) -> None:
    assert is_safe(answer, "bytekart") is expected


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        ("Return it within 10 days", True),
        ("Return it within 14 days", False),
        ("The money comes in 5-7 working days", True),
        ("The money comes in 5 to 7 business days", True),
        ("৫-৭ কর্মদিবসের মধ্যে", True),
        ("The money comes in 5-8 working days", False),
        ("The money comes in 7 hours", False),
    ],
)
def test_durations_at_aurora(answer: str, expected: bool) -> None:
    assert is_safe(answer, "aurora", 2) is expected


def test_duration_is_checked_against_the_version_in_force() -> None:
    assert not is_safe("Return it within 10 days", "aurora", 1)
