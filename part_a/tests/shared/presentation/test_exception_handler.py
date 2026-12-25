"""Checks what an error looks like to the caller and in the log."""

import io
from collections.abc import Iterator

import pytest
from fastapi import APIRouter, FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

from src.shared.domain.errors import ConflictError
from tests.conftest import read_application_log_entries

failing_router = APIRouter()


class Message(BaseModel):
    seq: int


@failing_router.post("/test-conflict")
async def raise_conflict(message: Message) -> None:
    raise ConflictError("Already decided")


@failing_router.get("/test-crash")
async def crash() -> None:
    raise RuntimeError("a detail nobody outside may see")


@pytest.fixture
def client(application: FastAPI) -> Iterator[TestClient]:
    application.include_router(failing_router)

    # The test client would otherwise raise an unexpected error instead of returning the 500.
    with TestClient(application, raise_server_exceptions=False) as client:
        yield client


def test_expected_errors_share_one_response_shape(client: TestClient) -> None:
    conflict = client.post("/test-conflict", json={"seq": 1})
    invalid = client.post("/test-conflict", json={"seq": "x"})
    unknown_path = client.get("/nothing-here")

    assert (conflict.status_code, conflict.json()) == (
        409,
        {"error": "conflict", "message": "Already decided"},
    )
    assert (invalid.status_code, invalid.json()["error"]) == (422, "invalid_request")
    assert "body.seq" in invalid.json()["message"]
    assert (unknown_path.status_code, unknown_path.json()["error"]) == (404, "not_found")


def test_refused_request_is_logged_without_its_query_string(
    client: TestClient, log_output: io.StringIO
) -> None:
    client.get("/nothing-here?key=secret")

    [log_entry] = read_application_log_entries(log_output)
    assert (log_entry["path"], log_entry["status_code"]) == ("/nothing-here", 404)
    assert "secret" not in str(log_entry)


def test_unexpected_error_is_logged_but_not_shown(
    client: TestClient, log_output: io.StringIO
) -> None:
    response = client.get("/test-crash")

    assert (response.status_code, response.json()) == (500, {"error": "internal_error"})

    [log_entry] = read_application_log_entries(log_output)
    assert "RuntimeError: a detail nobody outside may see" in log_entry["exception"]
