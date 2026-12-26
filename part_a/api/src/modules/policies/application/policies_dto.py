"""The data the policies service returns."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class PolicyDTO(BaseModel):
    """One version of a brand's policy."""

    model_config = ConfigDict(from_attributes=True)

    version: int
    effective_from: datetime
    # The markdown text, which is the whole policy.
    body: str
    created_by: str
