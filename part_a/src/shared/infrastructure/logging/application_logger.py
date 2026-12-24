"""The one logger of the app. It writes one JSON object per line.

Pass details as fields, so that they can be searched:

    application_logger.info("Refund sent", order_id="ORD-2001", attempts=2)

The tenant and event id are added to every line of a request once they are known, so the
code that logs does not have to pass them along.
"""

import json
import logging
import sys
from collections.abc import Iterable
from contextvars import ContextVar

import structlog
from structlog.typing import EventDict, WrappedLogger

# structlog hands every line to Python's own logging. The web server and the libraries log
# there too, so all lines meet in one formatter and come out in one shape.
structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
    ],
    logger_factory=structlog.stdlib.LoggerFactory(),
    wrapper_class=structlog.stdlib.BoundLogger,
    cache_logger_on_first_use=True,
)

application_logger: structlog.stdlib.BoundLogger = structlog.stdlib.get_logger("markopolo_fde")

# Holds a dictionary that is changed in place, not replaced. FastAPI runs parts of one request
# in different threads, each with a copy of the context. The copies share this dictionary.
# structlog.contextvars is not used, because a value it sets in one thread stays in that thread.
_log_context: ContextVar[dict[str, str] | None] = ContextVar("log_context", default=None)


def start_log_context() -> None:
    """Begin a new request or job with nothing known about it."""

    _log_context.set({})


def add_to_log_context(**known_values: str) -> None:
    """Add values, such as `tenant` or `event_id`, to every later line of this request."""

    log_context = _log_context.get()

    if log_context is None:
        raise RuntimeError("start_log_context must be called first")

    log_context.update(known_values)


def create_log_formatter(secret_values: Iterable[str]) -> logging.Formatter:
    """Build the formatter that turns every record into one line of JSON.

    Code must not log secrets at all. Blanking them is the safety net for text the code does
    not write itself, such as the message of an error raised by a library.
    """

    # Escaped the way JSON escapes them, so they are still found in the finished line.
    escaped_secrets = [
        json.dumps(secret_value, ensure_ascii=False)[1:-1] for secret_value in secret_values
    ]

    def hide_secrets(_logger: WrappedLogger, _method_name: str, log_line: str) -> str:
        for escaped_secret in escaped_secrets:
            log_line = log_line.replace(escaped_secret, "[hidden]")

        return log_line

    return structlog.stdlib.ProcessorFormatter(
        processors=[
            structlog.stdlib.add_log_level,
            structlog.stdlib.add_logger_name,
            structlog.processors.TimeStamper(fmt="iso", utc=True, key="time"),
            _add_log_context,
            structlog.processors.format_exc_info,
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            # "event" would be confusing here, where an event is a customer message.
            structlog.processors.EventRenamer("message"),
            # Bangla text stays readable in the log.
            structlog.processors.JSONRenderer(ensure_ascii=False),
            # Works on the finished line, so it must stay last.
            hide_secrets,
        ]
    )


def configure_logging(secret_values: Iterable[str]) -> None:
    """Send every log line of the process, the web server's included, through the formatter."""

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(create_log_formatter(secret_values))

    root_logger = logging.getLogger()
    root_logger.handlers = [handler]
    root_logger.setLevel(logging.INFO)

    # Uvicorn sets up its own plain-text output before it loads the app.
    for server_logger_name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        server_logger = logging.getLogger(server_logger_name)
        server_logger.handlers = []
        server_logger.propagate = True


def _add_log_context(_logger: WrappedLogger, _method_name: str, event_dict: EventDict) -> EventDict:
    """Add what is known about the request. A field passed in the log call itself wins."""

    return {**(_log_context.get() or {}), **event_dict}
