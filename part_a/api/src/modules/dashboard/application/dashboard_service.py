"""Puts the figures of one brand together for the dashboard."""

from datetime import UTC, datetime, timedelta

from src.modules.audit.application.audit_service import AuditService
from src.modules.conversations.application.message_figures_service import MessageFiguresService
from src.modules.dashboard.application.dashboard_dto import DashboardDTO, RefundFiguresDTO
from src.modules.dashboard.domain.alert_rules import BrandFigures, find_alerts
from src.modules.refunds.application.refund_requests_service import RefundRequestsService
from src.modules.refunds.domain.refund_words import RefundStatus


class DashboardService:
    """Reads only. Every figure comes from the service of the module that owns the data."""

    def __init__(
        self,
        audit_service: AuditService,
        message_figures_service: MessageFiguresService,
        refund_requests_service: RefundRequestsService,
    ) -> None:
        self._audit_service = audit_service
        self._message_figures_service = message_figures_service
        self._refund_requests_service = refund_requests_service

    async def report(self, period_hours: int) -> DashboardDTO:
        """Return the brand's figures over the last `period_hours` hours."""

        now = datetime.now(UTC)
        since = now - timedelta(hours=period_hours)
        messages = await self._message_figures_service.summarise(since)
        model_use = await self._audit_service.summarise_model_use(since)
        refunds = await self._count_waiting_refunds()
        average_cost_per_message_usd = (
            model_use.total_cost_usd / model_use.message_count if model_use.message_count else None
        )
        figures = BrandFigures(
            message_count=messages.message_count,
            degraded_message_count=messages.degraded_message_count,
            stuck_message_count=messages.stuck_message_count,
            refund_needing_person_count=refunds.needing_person_count,
            oldest_pending_approval_at=refunds.oldest_pending_approval_at,
            p95_wait_ms=messages.p95_wait_ms,
            average_cost_per_message_usd=average_cost_per_message_usd,
        )

        return DashboardDTO(
            period_hours=period_hours,
            messages=messages,
            model_use=model_use,
            refunds=refunds,
            average_cost_per_message_usd=average_cost_per_message_usd,
            alerts=find_alerts(figures, now),
        )

    async def _count_waiting_refunds(self) -> RefundFiguresDTO:
        """Count the unfinished refunds by what they wait for.

        ponytail: this loads every unfinished refund to count them. The list is short while
        people keep up with it. Count in the database when it is not.
        """

        unfinished_refunds = await self._refund_requests_service.list_unfinished()
        pending_approvals = [
            refund
            for refund in unfinished_refunds
            if refund.status == RefundStatus.PENDING_APPROVAL
        ]

        return RefundFiguresDTO(
            pending_approval_count=len(pending_approvals),
            # The list is ordered, the oldest first.
            oldest_pending_approval_at=(
                pending_approvals[0].created_at if pending_approvals else None
            ),
            needing_person_count=sum(
                refund.status == RefundStatus.NEEDS_HUMAN for refund in unfinished_refunds
            ),
        )
