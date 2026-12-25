"""Gives an admin endpoint a database session for the tenant named in its path."""

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from src.shared.infrastructure.logging.application_logger import add_to_log_context
from src.shared.infrastructure.persistence.database import open_tenant_session


async def provide_admin_tenant_session(
    tenant: str, request: Request
) -> AsyncIterator[AsyncSession]:
    """Open the session for `/admin/{tenant}/...` and close it once the request is over."""

    async with await open_tenant_session(request.app.state.database_engine, tenant) as session:
        request.state.tenant = tenant
        add_to_log_context(tenant=tenant)

        yield session


AdminTenantSession = Annotated[AsyncSession, Depends(provide_admin_tenant_session)]
