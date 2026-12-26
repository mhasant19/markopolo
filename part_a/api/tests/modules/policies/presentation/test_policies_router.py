"""Checks the policy endpoints as an admin uses them."""

from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from tests.conftest import SIGNED_IN, OpenTenantSession
from tests.fixtures.policy_fixtures import POLICY_VERSIONS
from tests.fixtures.row_builders import build_policy

URL = "/admin/bytekart/policies"
NEW_VERSION = {"effective_from": "2027-01-01T00:00:00+06:00", "body": "# নতুন policy"}


async def test_new_version_is_listed_without_a_restart(
    client: TestClient, open_tenant_session: OpenTenantSession
) -> None:
    session = await open_tenant_session("bytekart")
    session.add(build_policy(**POLICY_VERSIONS["bytekart", 1]))
    await session.commit()

    added = client.post(URL, json=NEW_VERSION, auth=SIGNED_IN)
    listed = client.get(URL, auth=SIGNED_IN)

    assert (added.status_code, added.json()) == (201, {"version": 2})

    newest, oldest = listed.json()
    assert (newest["version"], newest["body"], newest["created_by"]) == (2, "# নতুন policy", "Rahim")
    assert datetime.fromisoformat(newest["effective_from"]) == datetime.fromisoformat(
        NEW_VERSION["effective_from"]
    )
    assert (oldest["version"], oldest["body"]) == (1, POLICY_VERSIONS["bytekart", 1]["body"])


@pytest.mark.parametrize(
    "wrong_value",
    [{"body": ""}, {"effective_from": "2027-01-01T00:00:00"}, {"effective_from": "tomorrow"}],
    ids=["empty text", "no time zone", "not a date"],
)
def test_wrong_request_is_refused(client: TestClient, wrong_value: dict[str, str]) -> None:
    response = client.post(URL, json=NEW_VERSION | wrong_value, auth=SIGNED_IN)

    assert (response.status_code, response.json()["error"]) == (422, "invalid_request")
    assert client.get(URL, auth=SIGNED_IN).json() == []


def test_policies_need_the_admin_password(client: TestClient) -> None:
    assert client.post(URL, json=NEW_VERSION).status_code == 401
    assert client.get(URL).status_code == 401
