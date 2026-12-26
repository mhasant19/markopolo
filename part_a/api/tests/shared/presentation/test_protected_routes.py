"""Checks that a protected route refuses a caller before it does anything else."""

import pytest
from fastapi import APIRouter, FastAPI, Request
from fastapi.testclient import TestClient
from pydantic import BaseModel

from src.shared.presentation.protected_routes import AdminRoute, WebhookRoute
from tests.conftest import (
    SIGNED_IN,
    TEST_ADMIN_PASSWORD,
    TEST_AURORA_ADMIN_PASSWORD,
    TEST_WEBHOOK_KEY,
)

webhook_router = APIRouter(route_class=WebhookRoute)
admin_router = APIRouter(route_class=AdminRoute)


class Message(BaseModel):
    seq: int


@webhook_router.post("/test-webhook")
async def receive_message(message: Message) -> dict[str, int]:
    return {"seq": message.seq}


@admin_router.get("/test-admin")
async def get_signed_in_person(request: Request) -> dict[str, str]:
    return {"user": request.state.user}


@admin_router.post("/test-admin")
async def change_something() -> None:
    pass


@admin_router.get("/test-admin/{tenant}")
async def get_brand_data(tenant: str) -> dict[str, str]:
    return {"tenant": tenant}


@pytest.fixture(autouse=True)
def protected_endpoints(application: FastAPI) -> None:
    application.include_router(webhook_router)
    application.include_router(admin_router)


@pytest.mark.parametrize(
    "headers",
    [{}, {"X-Webhook-Key": "wrong"}, {"X-Webhook-Key": TEST_ADMIN_PASSWORD}],
    ids=["no key", "wrong key", "admin password"],
)
def test_webhook_refuses_a_caller_without_the_key(
    client: TestClient, headers: dict[str, str]
) -> None:
    # The body is not even JSON. An answer of 401 and not 422 shows that it was never read.
    response = client.post("/test-webhook", content="not json", headers=headers)

    assert response.status_code == 401
    assert response.json()["error"] == "unauthorized"


def test_webhook_key_is_not_accepted_in_the_url(client: TestClient) -> None:
    response = client.post(f"/test-webhook?X-Webhook-Key={TEST_WEBHOOK_KEY}", json={"seq": 1})

    assert response.status_code == 401


def test_webhook_accepts_the_key(client: TestClient) -> None:
    response = client.post(
        "/test-webhook", json={"seq": 1}, headers={"X-Webhook-Key": TEST_WEBHOOK_KEY}
    )

    assert response.json() == {"seq": 1}


@pytest.mark.parametrize(
    "credentials",
    [None, ("Rahim", "wrong"), ("Rahim", TEST_WEBHOOK_KEY), ("", TEST_ADMIN_PASSWORD)],
    ids=["none", "wrong password", "webhook key", "no name"],
)
def test_admin_refuses_a_caller_who_is_not_signed_in(
    client: TestClient, credentials: tuple[str, str] | None
) -> None:
    response = client.get("/test-admin", auth=credentials)

    assert response.status_code == 401
    # This header is what makes a browser show its sign-in window.
    assert response.headers["WWW-Authenticate"].startswith("Basic")


def test_admin_request_knows_its_person(client: TestClient) -> None:
    assert client.get("/test-admin", auth=SIGNED_IN).json() == {"user": "Rahim"}


@pytest.mark.parametrize(
    ("password", "tenant", "expected_status"),
    [
        (TEST_AURORA_ADMIN_PASSWORD, "aurora", 200),
        (TEST_AURORA_ADMIN_PASSWORD, "bytekart", 401),
        (TEST_ADMIN_PASSWORD, "bytekart", 200),
    ],
)
def test_brand_admin_cannot_read_another_brand(
    client: TestClient, password: str, tenant: str, expected_status: int
) -> None:
    response = client.get(f"/test-admin/{tenant}", auth=("Rahim", password))

    assert response.status_code == expected_status


@pytest.mark.parametrize(
    ("origin", "expected_status"),
    [("cross-site", 401), ("same-site", 401), ("same-origin", 200), ("none", 200)],
)
def test_another_website_cannot_use_the_saved_password(
    client: TestClient, origin: str, expected_status: int
) -> None:
    response = client.post("/test-admin", auth=SIGNED_IN, headers={"Sec-Fetch-Site": origin})

    assert response.status_code == expected_status
