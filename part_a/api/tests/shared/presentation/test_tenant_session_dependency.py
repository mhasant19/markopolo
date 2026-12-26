"""Checks that an admin request works on the tenant named in its path."""

import io

import pytest
from fastapi import APIRouter, FastAPI, Request
from fastapi.testclient import TestClient
from sqlalchemy import select

from src.modules.orders.infrastructure.orders_models import Order
from src.shared.infrastructure.logging.application_logger import application_logger
from src.shared.presentation.tenant_session_dependency import AdminTenantSession
from tests.conftest import OpenTenantSession, read_application_log_entries
from tests.fixtures.row_builders import build_order

tenant_router = APIRouter()


@tenant_router.get("/test-tenant/{tenant}")
async def get_tenant_orders(request: Request, session: AdminTenantSession) -> dict:
    application_logger.info("Listing orders")

    return {
        "tenant": request.state.tenant,
        "order_ids": list(await session.scalars(select(Order.order_id))),
    }


@pytest.fixture(autouse=True)
def tenant_endpoint(application: FastAPI) -> None:
    application.include_router(tenant_router)


async def test_admin_request_gets_the_session_of_its_tenant(
    client: TestClient, open_tenant_session: OpenTenantSession
) -> None:
    session = await open_tenant_session("aurora")
    session.add(build_order())
    await session.commit()

    aurora_response = client.get("/test-tenant/aurora")
    bytekart_response = client.get("/test-tenant/bytekart")

    assert aurora_response.json() == {"tenant": "aurora", "order_ids": ["ORD-2001"]}
    assert bytekart_response.json() == {"tenant": "bytekart", "order_ids": []}


def test_unknown_tenant_is_refused(client: TestClient) -> None:
    response = client.get("/test-tenant/public")

    assert (response.status_code, response.json()["error"]) == (422, "unknown_tenant")


def test_log_lines_of_the_request_name_the_tenant(
    client: TestClient, log_output: io.StringIO
) -> None:
    client.get("/test-tenant/aurora")

    [log_entry] = read_application_log_entries(log_output)
    assert log_entry["tenant"] == "aurora"
