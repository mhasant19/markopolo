"""Checks the versions on the client's real policy files."""

from datetime import UTC, datetime

import pytest

from scripts.process_policies import POLICIES_FOLDER, read_versions, store_versions
from src.config.settings import Settings
from src.modules.policies.infrastructure.policies_query import PoliciesQuery
from tests.conftest import OpenTenantSession
from tests.fixtures.policy_fixtures import POLICY_VERSIONS


def read_real_versions() -> dict:
    return {
        file.stem: read_versions(file.read_text(encoding="utf-8"))
        for file in POLICIES_FOLDER.glob("*.md")
    }


def test_real_files_give_the_four_versions() -> None:
    versions = {
        (tenant, number): version
        for tenant, found in read_real_versions().items()
        for number, version in enumerate(found, start=1)
    }

    assert {key: version.body for key, version in versions.items()} == {
        key: values["body"] for key, values in POLICY_VERSIONS.items()
    }
    assert {
        key: version.effective_from.date().isoformat() for key, version in versions.items()
    } == {
        ("aurora", 1): "2026-03-01",
        ("aurora", 2): "2026-11-15",
        ("bytekart", 1): "2026-10-10",
        ("greenleaf", 1): "2026-09-01",
    }


@pytest.mark.parametrize(
    "text",
    [
        "# Policy\n- No date.\n",
        "Updated: 2026-01-01\n## Notice (2026-02-01)\n- A\n## Notice (2026-03-01)\n- B\n",
    ],
    ids=["no date", "two notices"],
)
def test_file_that_is_not_understood_is_refused(text: str) -> None:
    with pytest.raises(ValueError):
        read_versions(text)


async def test_versions_are_stored_once_and_apply_from_midnight_in_bangladesh(
    settings: Settings, open_tenant_session: OpenTenantSession
) -> None:
    versions = read_real_versions()

    first_counts = await store_versions(settings.database_url, versions)
    second_counts = await store_versions(settings.database_url, versions)

    assert first_counts == {"aurora": 2, "bytekart": 1, "greenleaf": 1}
    assert second_counts == {"aurora": 0, "bytekart": 0, "greenleaf": 0}

    # Midnight in Bangladesh is 18:00 UTC of the day before.
    policies_query = PoliciesQuery(await open_tenant_session("aurora"))
    before = await policies_query.find_in_force(datetime(2026, 11, 14, 17, 59, tzinfo=UTC))
    after = await policies_query.find_in_force(datetime(2026, 11, 14, 18, 0, tzinfo=UTC))
    assert (before.version, after.version) == (1, 2)
