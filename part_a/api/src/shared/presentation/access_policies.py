"""Decides who may use an endpoint. Each policy answers one yes-or-no question."""

import hmac
from collections.abc import Mapping

from pydantic import SecretStr


class WebhookAccessPolicy:
    """May this caller send customer messages?"""

    def __init__(self, webhook_secret_key: SecretStr) -> None:
        self._webhook_secret_key = webhook_secret_key

    def allows(self, presented_key: str) -> bool:
        return _is_same_secret(presented_key, self._webhook_secret_key)


class AdminAccessPolicy:
    """May this person use the admin endpoints of this brand?"""

    def __init__(
        self, admin_password: SecretStr, brand_admin_passwords: Mapping[str, SecretStr]
    ) -> None:
        self._admin_password = admin_password
        self._brand_admin_passwords = brand_admin_passwords

    def allows(self, person_name: str, presented_password: str, tenant: str) -> bool:
        """The admin password opens every brand. A brand's own password opens that brand only.

        A password is shared, so a name is required: the audit must say who decided.
        """

        has_name = bool(person_name.strip())
        brand_password = self._brand_admin_passwords.get(tenant)
        is_admin_of_all_brands = _is_same_secret(presented_password, self._admin_password)
        is_admin_of_this_brand = brand_password is not None and _is_same_secret(
            presented_password, brand_password
        )

        return (is_admin_of_all_brands or is_admin_of_this_brand) and has_name


def _is_same_secret(presented_value: str, secret: SecretStr) -> bool:
    """Compare in constant time, so response times do not reveal how much of a guess is right."""

    return hmac.compare_digest(
        presented_value.encode("utf-8"), secret.get_secret_value().encode("utf-8")
    )
