"""Splits the client's policy files into versions and stores them, each with its own brand.

    uv run python -m scripts.process_policies

The brands must exist first. Running it again adds only versions that are missing.

A file holds the first version and may end with a notice. The notice makes a second version: the
whole text with the notice, in force from the date of the notice.
"""

import asyncio
import re
from datetime import datetime
from pathlib import Path
from typing import NamedTuple

from src.config.settings import DatabaseSettings
from src.modules.audit.application.audit_service import AuditService
from src.modules.policies.application.policies_service import PoliciesService
from src.shared.infrastructure.persistence.database import (
    create_database_engine,
    open_tenant_session,
)

# One file for each brand, named after it.
POLICIES_FOLDER = Path(__file__).parents[3] / "task" / "data" / "policies"

_UPDATED_LINE = re.compile(r"^Updated: (\S+)$", re.MULTILINE)
_NOTICE_HEADING = re.compile(r"^## Notice \((\S+)\)$", re.MULTILINE)


class PolicyVersion(NamedTuple):
    effective_from: datetime
    body: str


def read_versions(text: str) -> list[PolicyVersion]:
    """Return the versions that a policy file holds, the oldest first."""

    updated_line = _UPDATED_LINE.search(text)
    notices = list(_NOTICE_HEADING.finditer(text))

    if updated_line is None or len(notices) > 1:
        raise ValueError("A policy needs one `Updated:` line and at most one notice")

    if not notices:
        return [PolicyVersion(_start_of_day(updated_line[1]), text)]

    [notice] = notices

    return [
        PolicyVersion(_start_of_day(updated_line[1]), text[: notice.start()].rstrip() + "\n"),
        PolicyVersion(_start_of_day(notice[1]), text),
    ]


async def store_versions(
    database_url: str, versions_by_tenant: dict[str, list[PolicyVersion]]
) -> dict[str, int]:
    """Store the versions that are missing, and return how many were added for each brand."""

    engine = create_database_engine(database_url)
    added_counts = {}

    try:
        for tenant, versions in versions_by_tenant.items():
            async with await open_tenant_session(engine, tenant) as session:
                policies_service = PoliciesService(session, AuditService(session))
                stored = {
                    (policy.effective_from, policy.body)
                    for policy in await policies_service.list_versions()
                }
                missing = [version for version in versions if version not in stored]

                for version in missing:
                    await policies_service.add_version(
                        body=version.body,
                        effective_from=version.effective_from,
                        created_by="process_policies",
                    )

                added_counts[tenant] = len(missing)
    finally:
        await engine.dispose()

    return added_counts


def _start_of_day(day: str) -> datetime:
    """Return midnight in Bangladesh, where the brands and their customers are."""

    return datetime.fromisoformat(f"{day}T00:00:00+06:00")


def main() -> None:
    versions_by_tenant = {
        file.stem: read_versions(file.read_text(encoding="utf-8"))
        for file in sorted(POLICIES_FOLDER.glob("*.md"))
    }
    added_counts = asyncio.run(store_versions(DatabaseSettings().database_url, versions_by_tenant))

    for tenant, versions in versions_by_tenant.items():
        added_count = added_counts[tenant]
        print(f"{tenant}: added {added_count}, already stored {len(versions) - added_count}")


if __name__ == "__main__":
    main()
