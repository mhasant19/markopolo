"""Passes dashboard requests to the dashboard service."""

from src.modules.dashboard.application.dashboard_dto import DashboardDTO
from src.modules.dashboard.application.dashboard_service import DashboardService


async def show_dashboard(dashboard_service: DashboardService, period_hours: int) -> DashboardDTO:
    return await dashboard_service.report(period_hours)
