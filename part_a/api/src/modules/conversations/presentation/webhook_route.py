"""The route class of the webhook: a failure still gives the customer something to read."""

from fastapi import Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from src.modules.agent.application.keyword_reader import detect_language
from src.modules.agent.application.reply_templates import TemplateName, render_reply
from src.shared.domain.errors import ApplicationError
from src.shared.infrastructure.logging.application_logger import application_logger
from src.shared.presentation.protected_routes import RouteHandler, WebhookRoute


class CustomerMessageRoute(WebhookRoute):
    """Answers with a reply for the customer when the message could not be handled at all.

    The message service already apologises for what fails while it works. This covers what it
    cannot: a database that is down, or an error before the message is stored. The global
    handler would return an error without a word for the customer.
    """

    def get_route_handler(self) -> RouteHandler:
        handle_message = super().get_route_handler()

        async def handle_request(request: Request) -> Response:
            try:
                return await handle_message(request)
            except (ApplicationError, RequestValidationError, HTTPException):
                # The caller sent something wrong. The global handler tells it what.
                raise
            except Exception as error:
                application_logger.error("The webhook could not answer", exc_info=error)
                language = detect_language(await _read_message_text(request))

                # 503 tells the caller that sending the same event again is worth it.
                return JSONResponse(
                    {
                        "error": "internal_error",
                        "reply": render_reply(TemplateName.SEND_AGAIN, language),
                        "language": language,
                    },
                    status_code=503,
                )

        return handle_request


async def _read_message_text(request: Request) -> str:
    """Return the customer's words, or nothing when the body cannot be read as a message."""

    try:
        return str((await request.json())["text"])
    except (ValueError, KeyError, TypeError):
        return ""
