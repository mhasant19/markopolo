"""Checks who each access policy lets in."""

import pytest
from pydantic import SecretStr

from src.shared.presentation.access_policies import AdminAccessPolicy, WebhookAccessPolicy


@pytest.mark.parametrize(
    ("presented_key", "is_allowed"),
    [("the-key", True), ("wrong", False), ("", False), ("ভুল", False)],
)
def test_webhook_policy_allows_only_the_key(presented_key: str, is_allowed: bool) -> None:
    assert WebhookAccessPolicy(SecretStr("the-key")).allows(presented_key) is is_allowed


@pytest.mark.parametrize(
    ("person_name", "presented_password", "is_allowed"),
    [
        ("Rahim", "the-password", True),
        ("Rahim", "wrong", False),
        ("Rahim", "", False),
        ("", "the-password", False),
        ("  ", "the-password", False),
    ],
)
def test_admin_policy_needs_a_name_and_the_password(
    person_name: str, presented_password: str, is_allowed: bool
) -> None:
    policy = AdminAccessPolicy(SecretStr("the-password"), {})

    assert policy.allows(person_name, presented_password, "aurora") is is_allowed


@pytest.mark.parametrize(
    ("presented_password", "tenant", "is_allowed"),
    [
        ("aurora-password", "aurora", True),
        ("aurora-password", "bytekart", False),
        # GreenLeaf has no password of its own.
        ("aurora-password", "greenleaf", False),
        ("the-password", "bytekart", True),
    ],
)
def test_brand_password_opens_its_own_brand_only(
    presented_password: str, tenant: str, is_allowed: bool
) -> None:
    policy = AdminAccessPolicy(
        SecretStr("the-password"),
        {"aurora": SecretStr("aurora-password"), "bytekart": SecretStr("bytekart-password")},
    )

    assert policy.allows("Rahim", presented_password, tenant) is is_allowed
