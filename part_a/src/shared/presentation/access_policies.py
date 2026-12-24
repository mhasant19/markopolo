"""Decides who may use an endpoint. Each policy answers one yes-or-no question."""

import hmac

from pydantic import SecretStr


class WebhookAccessPolicy:
    """May this caller send customer messages?"""

    def __init__(self, webhook_secret_key: SecretStr) -> None:
        self._webhook_secret_key = webhook_secret_key

    def allows(self, presented_key: str) -> bool:
        return _is_same_secret(presented_key, self._webhook_secret_key)


class AdminAccessPolicy:
    """May this person use the admin endpoints?"""

    def __init__(self, admin_password: SecretStr) -> None:
        self._admin_password = admin_password

    def allows(self, person_name: str, presented_password: str) -> bool:
        """The password is shared, so a name is required: the audit must say who decided."""

        has_name = bool(person_name.strip())

        return _is_same_secret(presented_password, self._admin_password) and has_name


def _is_same_secret(presented_value: str, secret: SecretStr) -> bool:
    """Compare in constant time, so response times do not reveal how much of a guess is right."""

    return hmac.compare_digest(
        presented_value.encode("utf-8"), secret.get_secret_value().encode("utf-8")
    )
