"""The shapes of the policy requests and responses."""

from pydantic import AwareDatetime, BaseModel


class AddPolicyVersionRequest(BaseModel):
    """A brand's whole new policy, and when it starts to apply."""

    # Must name its time zone. Without one, a policy could start hours early or late.
    effective_from: AwareDatetime
    # The markdown text.
    body: str


class AddPolicyVersionResponse(BaseModel):
    version: int
