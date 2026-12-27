"""The data the dashboard service returns."""

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel

from src.modules.audit.application.audit_dto import ModelUseDTO
from src.modules.conversations.application.conversations_dto import MessageFiguresDTO
from src.modules.dashboard.domain.alert_rules import Alert


class RefundFiguresDTO(BaseModel):
    """The refunds that wait for a person now, whenever they were asked for."""

    pending_approval_count: int
    # None when no refund waits for approval.
    oldest_pending_approval_at: datetime | None
    # The payment provider refused the refund, or every attempt to pay it failed.
    needing_person_count: int


class DashboardDTO(BaseModel):
    """How one brand did over the last `period_hours` hours."""

    period_hours: int
    messages: MessageFiguresDTO
    model_use: ModelUseDTO
    refunds: RefundFiguresDTO
    # None when no message needed a model. Too low when a step has no known cost.
    average_cost_per_message_usd: Decimal | None
    # Empty when every figure is within its limit.
    alerts: list[Alert]
