"""The health check, the only endpoint that needs no secret."""

from fastapi import APIRouter, Request

from src.shared.infrastructure.persistence.database import check_database_answers

health_router = APIRouter()


@health_router.get("/health")
async def get_health(request: Request) -> dict[str, str]:
    """Report that the app runs and can reach its database."""

    await check_database_answers(request.app.state.database_engine)

    return {"status": "ok"}
