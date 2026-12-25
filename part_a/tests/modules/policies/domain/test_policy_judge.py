"""Checks which answers of a judge can be used."""

import pytest

from src.modules.policies.domain.policy_judge import find_answer_problem
from tests.fixtures.policy_fixtures import POLICY_VERSIONS

BYTEKART_POLICY = POLICY_VERSIONS["bytekart", 1]["body"]


@pytest.mark.parametrize(
    ("verdict", "quote"),
    [
        ("allowed", "Cancellation: allowed until the order is shipped."),
        ("refused", "Address change: only before shipping."),
        ("refused", "ADDRESS change:\n  only   before\nshipping."),
        ("not_covered", None),
        ("cannot_tell", None),
        # Only `allowed` and `refused` rest on their quote.
        ("cannot_tell", "Not in the policy."),
    ],
)
def test_usable_answer(verdict: str, quote: str | None) -> None:
    assert find_answer_problem(verdict, quote, BYTEKART_POLICY) is None


@pytest.mark.parametrize(
    ("verdict", "quote", "expected_problem"),
    [
        ("yes", "Address change: only before shipping.", "verdict"),
        ("allowed", "Orders can always be cancelled.", "not in the policy"),
        ("refused", "Orders can never be cancelled.", "not in the policy"),
        ("allowed", "", "empty"),
        ("allowed", " \n ", "empty"),
        ("refused", None, "empty"),
    ],
)
def test_unusable_answer(verdict: str, quote: str | None, expected_problem: str) -> None:
    problem = find_answer_problem(verdict, quote, BYTEKART_POLICY)

    assert problem is not None
    assert expected_problem in problem


def test_quote_running_over_a_line_break_of_the_policy_is_usable() -> None:
    policy_text = "Orders can be cancelled\nuntil they are shipped."

    assert find_answer_problem("allowed", "cancelled until they are", policy_text) is None
