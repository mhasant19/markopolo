"""The admin endpoints with which a brand changes and reads its policy."""

from fastapi import APIRouter, Request, status

from src.modules.policies.application.policies_dto import PolicyDTO
from src.modules.policies.presentation import policies_controller
from src.modules.policies.presentation.policies_dependencies import TenantPoliciesService
from src.modules.policies.presentation.policies_schemas import (
    AddPolicyVersionRequest,
    AddPolicyVersionResponse,
)
from src.shared.presentation.protected_routes import AdminRoute

policies_router = APIRouter(prefix="/admin/{tenant}/policies", route_class=AdminRoute)


@policies_router.post("", status_code=status.HTTP_201_CREATED)
async def post_policy(
    policies_service: TenantPoliciesService, request_body: AddPolicyVersionRequest, request: Request
) -> AddPolicyVersionResponse:
    return await policies_controller.add_policy_version(
        policies_service, request_body, request.state.user
    )


@policies_router.get("")
async def get_policies(policies_service: TenantPoliciesService) -> list[PolicyDTO]:
    return await policies_controller.list_policy_versions(policies_service)
