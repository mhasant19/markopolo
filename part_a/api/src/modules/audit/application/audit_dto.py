"""The data the audit service returns."""

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from src.modules.audit.domain.audit_words import ActorType


class AuditEntryDTO(BaseModel):
    """One recorded decision: who decided what, when, and from which information."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    occurred_at: datetime
    event_id: str | None
    order_id: str | None
    actor_type: ActorType
    actor_name: str
    inputs: dict[str, Any]
    policy_version: int | None
    decision: str
    cost_usd: Decimal | None
    latency_ms: int | None
