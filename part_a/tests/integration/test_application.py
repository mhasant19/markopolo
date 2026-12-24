"""Checks what holds for every endpoint: access, error responses and logs.

The real webhook and admin endpoints come in later phases. The tests add small endpoints of
their own, built on the same route classes.
"""

import io
import json
import logging
from collections.abc import Iterator

import pytest
from anyio.to_thread import current_default_thread_limiter
from fastapi import APIRouter, FastAPI, Request
from fastapi.routing import iter_route_contexts
from fastapi.testclient import TestClient
from pydantic import BaseModel
from sqlalchemy import text

from src.shared.domain.errors import ConflictError
from src.shared.infrastructure.logging.application_logger import (
    application_logger,
    create_log_formatter,
)
from src.shared.presentation.protected_routes import AdminRoute, WebhookRoute
from src.shared.presentation.tenant_session_dependency import AdminTenantSession
from tests.conftest import TEST_ADMIN_PASSWORD, TEST_WEBHOOK_KEY

SIGNED_IN = ("Rahim", TEST_ADMIN_PASSWORD)


class Message(BaseModel):
    seq: int


def add_test_endpoints(application: FastAPI) -> None:
    webhook_router = APIRouter(route_class=WebhookRoute)
    admin_router = APIRouter(prefix="/admin/{tenant}", route_class=AdminRoute)

    @webhook_router.post("/test-webhook")
    def receive(message: Message) -> dict[str, int]:
        return {"seq": message.seq}

    @admin_router.get("/whoami")
    def whoami(request: Request, session: AdminTenantSession) -> dict[str, str]:
        session.execute(text("SELECT 1"))
        application_logger.info("Answering whoami")
        return {"user": request.state.user, "tenant": request.state.tenant}

    @admin_router.post("/conflict")
    def conflict(message: Message) -> None:
        raise ConflictError("Already decided")

    @admin_router.get("/crash")
    def crash(session: AdminTenantSession) -> None:
        raise RuntimeError(f"library text that quotes {TEST_WEBHOOK_KEY}")

    application.include_router(webhook_router)
    application.include_router(admin_router)


@pytest.fixture
def client(application: FastAPI) -> Iterator[TestClient]:
    add_test_endpoints(application)

    # The test client would otherwise raise an unexpected error instead of returning the 500.
    with TestClient(application, raise_server_exceptions=False) as client:
        yield client


@pytest.fixture
def log_output() -> Iterator[io.StringIO]:
    """Collect what the app's logger writes, in the format used in production."""

    output = io.StringIO()
    handler = logging.StreamHandler(output)
    handler.setFormatter(create_log_formatter([TEST_WEBHOOK_KEY, TEST_ADMIN_PASSWORD]))

    root_logger = logging.getLogger()
    earlier_level = root_logger.level
    root_logger.addHandler(handler)
    root_logger.setLevel(logging.INFO)
    yield output
    root_logger.removeHandler(handler)
    root_logger.setLevel(earlier_level)


def read_application_log_entries(log_output: io.StringIO) -> list[dict]:
    """Return the app's own log lines. The test client logs its requests there too."""

    log_entries = map(json.loads, log_output.getvalue().splitlines())

    return [log_entry for log_entry in log_entries if log_entry["logger"] == "markopolo_fde"]


def test_health_is_open(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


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
    response = client.get("/admin/aurora/whoami", auth=credentials)

    assert response.status_code == 401
    # This header is what makes a browser show its sign-in window.
    assert response.headers["WWW-Authenticate"].startswith("Basic")


def test_admin_request_knows_its_person_and_tenant(client: TestClient) -> None:
    response = client.get("/admin/aurora/whoami", auth=SIGNED_IN)

    assert response.json() == {"user": "Rahim", "tenant": "aurora"}


def test_every_endpoint_but_health_needs_a_secret(application: FastAPI) -> None:
    """Looks at the real endpoints only, so a later one cannot be left open by accident."""

    open_paths = {
        context.path
        for context in iter_route_contexts(application.routes)
        if not isinstance(context.original_route, WebhookRoute | AdminRoute)
    }

    assert open_paths == {"/health"}


def test_expected_errors_share_one_response_shape(client: TestClient) -> None:
    conflict = client.post("/admin/aurora/conflict", json={"seq": 1}, auth=SIGNED_IN)
    unknown_tenant = client.get("/admin/public/whoami", auth=SIGNED_IN)
    invalid = client.post("/admin/aurora/conflict", json={"seq": "x"}, auth=SIGNED_IN)
    unknown_path = client.get("/nothing-here")

    assert (conflict.status_code, conflict.json()) == (
        409,
        {"error": "conflict", "message": "Already decided"},
    )
    assert (unknown_tenant.status_code, unknown_tenant.json()["error"]) == (422, "unknown_tenant")
    assert (invalid.status_code, invalid.json()["error"]) == (422, "invalid_request")
    assert "body.seq" in invalid.json()["message"]
    assert (unknown_path.status_code, unknown_path.json()["error"]) == (404, "not_found")


def test_unexpected_error_is_logged_but_not_shown(
    client: TestClient, log_output: io.StringIO
) -> None:
    response = client.get("/admin/aurora/crash", auth=SIGNED_IN)

    assert (response.status_code, response.json()) == (500, {"error": "internal_error"})

    [log_entry] = read_application_log_entries(log_output)
    assert "RuntimeError" in log_entry["exception"]
    assert log_entry["tenant"] == "aurora"
    assert TEST_WEBHOOK_KEY not in log_output.getvalue()


def test_log_names_the_tenant_of_its_own_request_only(
    client: TestClient, log_output: io.StringIO
) -> None:
    client.get("/admin/aurora/whoami", auth=SIGNED_IN)
    client.get("/nothing-here")

    whoami_entry, unknown_path_entry = read_application_log_entries(log_output)
    assert whoami_entry["tenant"] == "aurora"
    assert "tenant" not in unknown_path_entry
    assert unknown_path_entry["path"] == "/nothing-here"
    assert unknown_path_entry["status_code"] == 404


def test_library_logs_get_the_same_format(log_output: io.StringIO) -> None:
    logging.getLogger("some.library").warning("calling with %s", TEST_WEBHOOK_KEY)

    log_entry = json.loads(log_output.getvalue())
    assert log_entry["message"] == "calling with [hidden]"
    assert (log_entry["logger"], log_entry["level"]) == ("some.library", "warning")


def test_enough_worker_threads_for_fifty_requests(client: TestClient) -> None:
    async def read_thread_limit() -> float:
        return current_default_thread_limiter().total_tokens

    assert client.portal.call(read_thread_limit) >= 50
