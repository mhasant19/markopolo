"""Gives an admin endpoint a database session for the tenant named in its path."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from src.shared.infrastructure.logging.application_logger import add_to_log_context
from src.shared.infrastructure.persistence.database import open_tenant_session


def provide_admin_tenant_session(tenant: str, request: Request) -> Iterator[Session]:
    """Open the session for `/admin/{tenant}/...` and close it once the request is over."""

    with open_tenant_session(request.app.state.database_engine, tenant) as session:
        request.state.tenant = tenant
        add_to_log_context(tenant=tenant)

        yield session


AdminTenantSession = Annotated[Session, Depends(provide_admin_tenant_session)]
