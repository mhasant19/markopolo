"""Checks the shape of a log line and what is added to it or hidden from it."""

import io
import json
import logging
from contextvars import copy_context

from src.shared.infrastructure.logging.application_logger import (
    add_to_log_context,
    application_logger,
    start_log_context,
)
from tests.conftest import TEST_WEBHOOK_KEY, read_application_log_entries


def test_library_logs_get_the_same_format(log_output: io.StringIO) -> None:
    logging.getLogger("some.library").warning("calling with %s", TEST_WEBHOOK_KEY)

    log_entry = json.loads(log_output.getvalue())
    assert log_entry["message"] == "calling with [hidden]"
    assert (log_entry["logger"], log_entry["level"]) == ("some.library", "warning")


def test_secret_inside_an_exception_is_hidden(log_output: io.StringIO) -> None:
    error = RuntimeError(f"library text that quotes {TEST_WEBHOOK_KEY}")
    application_logger.error("Failed", exc_info=error)

    [log_entry] = read_application_log_entries(log_output)
    assert "library text that quotes [hidden]" in log_entry["exception"]


def test_context_is_added_until_a_new_one_starts(log_output: io.StringIO) -> None:
    start_log_context()

    # A task started during a request runs in a copy of the request's context like this.
    copy_context().run(add_to_log_context, tenant="aurora")
    application_logger.info("First request", order_id="ORD-2001")

    start_log_context()
    application_logger.info("Second request")

    first_entry, second_entry = read_application_log_entries(log_output)
    assert (first_entry["tenant"], first_entry["order_id"]) == ("aurora", "ORD-2001")
    assert "tenant" not in second_entry
