"""Puts the figures of one brand together for the dashboard."""

from datetime import UTC, datetime, timedelta

from src.modules.audit.application.audit_service import AuditService
from src.modules.conversations.application.message_figures_service import MessageFiguresService
from src.modules.dashboard.application.dashboard_dto import DashboardDTO


class DashboardService:
    """Reads only. Every figure comes from the service of the module that owns the data."""

    def __init__(
        self, audit_service: AuditService, message_figures_service: MessageFiguresService
    ) -> None:
        self._audit_service = audit_service
        self._message_figures_service = message_figures_service

    async def report(self, period_hours: int) -> DashboardDTO:
        """Return the brand's figures over the last `period_hours` hours."""

        since = datetime.now(UTC) - timedelta(hours=period_hours)
        model_use = await self._audit_service.summarise_model_use(since)

        return DashboardDTO(
            period_hours=period_hours,
            messages=await self._message_figures_service.summarise(since),
            model_use=model_use,
            average_cost_per_message_usd=(
                model_use.total_cost_usd / model_use.message_count
                if model_use.message_count
                else None
            ),
        )
