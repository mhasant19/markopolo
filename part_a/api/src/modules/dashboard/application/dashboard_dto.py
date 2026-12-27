"""The data the dashboard service returns."""

from decimal import Decimal

from pydantic import BaseModel

from src.modules.audit.application.audit_dto import ModelUseDTO
from src.modules.conversations.application.conversations_dto import MessageFiguresDTO


class DashboardDTO(BaseModel):
    """How one brand did over the last `period_hours` hours."""

    period_hours: int
    messages: MessageFiguresDTO
    model_use: ModelUseDTO
    # None when no message needed a model. Too low when a step has no known cost.
    average_cost_per_message_usd: Decimal | None
