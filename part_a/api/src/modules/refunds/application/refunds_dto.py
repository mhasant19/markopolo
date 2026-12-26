"""The data the refund services return."""

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from src.modules.orders.application.orders_dto import OrderDTO
from src.modules.policies.domain.policy_decision import PolicyDecision
from src.modules.refunds.domain.refund_words import (
    RefundRequestOutcome,
    RefundStatus,
    RefusalReason,
)


class RefundDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    order_id: str
    amount_bdt: int
    reason: str
    status: RefundStatus
    event_id: str
    attempts: int
    next_attempt_at: datetime | None
    last_error: str | None
    created_at: datetime


@dataclass(frozen=True, kw_only=True)
class RefundRequestDTO:
    """What came of a customer's request for a refund."""

    outcome: RefundRequestOutcome
    # None when the customer has no such order.
    order: OrderDTO | None = None
    # Set only when the outcome is `refused`.
    refusal_reason: RefusalReason | None = None
    # Set only when the outcome is `already_requested`.
    existing_refund_status: RefundStatus | None = None
    # None when the policy was not consulted.
    policy_decision: PolicyDecision | None = None


@dataclass(frozen=True, kw_only=True)
class PendingApprovalDTO:
    """A refund waiting for a person, with what that person needs to decide."""

    refund: RefundDTO
    # The order as it was when the refund was asked for, as recorded in the audit.
    order: dict[str, Any]
    # Each judge's verdict and the policy sentence it quoted.
    judges: list[dict[str, Any]]
    # None when the message is not in the audit.
    customer_message: str | None
