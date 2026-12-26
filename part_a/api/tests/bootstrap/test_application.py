"""Checks what holds for the assembled app as a whole."""

import inspect
import io

from fastapi import FastAPI
from fastapi.routing import iter_route_contexts
from fastapi.testclient import TestClient

from src.shared.presentation.protected_routes import AdminRoute, WebhookRoute
from tests.conftest import SIGNED_IN, read_application_log_entries


def test_every_endpoint_but_health_needs_a_secret(application: FastAPI) -> None:
    """A later endpoint cannot be left open by accident."""

    open_paths = {
        context.path
        for context in iter_route_contexts(application.routes)
        if not isinstance(context.original_route, WebhookRoute | AdminRoute)
    }

    assert open_paths == {"/health"}


def test_log_names_the_tenant_of_its_own_request_only(
    client: TestClient, log_output: io.StringIO
) -> None:
    # Without a filter the audit endpoint refuses the request, which logs a line.
    client.get("/admin/aurora/audit", auth=SIGNED_IN)
    client.get("/nothing-here")

    aurora_entry, unknown_path_entry = read_application_log_entries(log_output)
    assert aurora_entry["tenant"] == "aurora"
    assert "tenant" not in unknown_path_entry


def test_every_endpoint_is_asynchronous(application: FastAPI) -> None:
    """FastAPI accepts a plain function too, and would quietly run it in a thread."""

    for context in iter_route_contexts(application.routes):
        assert inspect.iscoroutinefunction(context.original_route.endpoint), context.path
