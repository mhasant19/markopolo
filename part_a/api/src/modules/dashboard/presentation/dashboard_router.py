"""The admin endpoint that shows how one brand is doing."""

from typing import Annotated

from fastapi import APIRouter, Query

from src.config.constants import DASHBOARD_DEFAULT_PERIOD_HOURS, DASHBOARD_MAX_PERIOD_HOURS
from src.modules.dashboard.application.dashboard_dto import DashboardDTO
from src.modules.dashboard.presentation import dashboard_controller
from src.modules.dashboard.presentation.dashboard_dependencies import TenantDashboardService
from src.shared.presentation.protected_routes import AdminRoute

dashboard_router = APIRouter(prefix="/admin/{tenant}", route_class=AdminRoute)


@dashboard_router.get("/dashboard")
async def get_dashboard(
    dashboard_service: TenantDashboardService,
    hours: Annotated[int, Query(ge=1, le=DASHBOARD_MAX_PERIOD_HOURS)] = (
        DASHBOARD_DEFAULT_PERIOD_HOURS
    ),
) -> DashboardDTO:
    return await dashboard_controller.show_dashboard(dashboard_service, hours)
