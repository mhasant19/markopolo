"""Passes policy requests to the policies service."""

from src.modules.policies.application.policies_dto import PolicyDTO
from src.modules.policies.application.policies_service import PoliciesService
from src.modules.policies.presentation.policies_schemas import (
    AddPolicyVersionRequest,
    AddPolicyVersionResponse,
)


async def add_policy_version(
    policies_service: PoliciesService, request_body: AddPolicyVersionRequest, admin_name: str
) -> AddPolicyVersionResponse:
    policy = await policies_service.add_version(
        body=request_body.body,
        effective_from=request_body.effective_from,
        created_by=admin_name,
    )

    return AddPolicyVersionResponse(version=policy.version)


async def list_policy_versions(policies_service: PoliciesService) -> list[PolicyDTO]:
    return await policies_service.list_versions()
