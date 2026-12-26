"""Gives a policy endpoint its service."""

from typing import Annotated

from fastapi import Depends

from src.modules.audit.application.audit_service import AuditService
from src.modules.policies.application.policies_service import PoliciesService
from src.shared.presentation.tenant_session_dependency import AdminTenantSession


async def provide_policies_service(session: AdminTenantSession) -> PoliciesService:
    return PoliciesService(session, AuditService(session))


TenantPoliciesService = Annotated[PoliciesService, Depends(provide_policies_service)]
