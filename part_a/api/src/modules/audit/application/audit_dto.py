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


class ModelUseDTO(BaseModel):
    """What the models cost and how long they took over a period."""

    model_config = ConfigDict(from_attributes=True)

    # A step is one time a model was asked about a message: to read it, or to check the policy.
    step_count: int
    # Messages with at least one such step.
    message_count: int
    # Over the steps with a known cost. With steps without one, the real total is higher.
    total_cost_usd: Decimal
    # A provider that fails or times out reports no cost.
    step_without_cost_count: int
    # None when no model was asked in the period.
    average_latency_ms: int | None
    p95_latency_ms: int | None
