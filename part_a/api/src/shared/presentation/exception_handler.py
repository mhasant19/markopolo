"""The one place that turns an error into a log line and a response."""

from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from src.shared.domain.errors import ApplicationError, InvalidRequestError
from src.shared.infrastructure.logging.application_logger import application_logger


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ApplicationError, _handle_application_error)
    app.add_exception_handler(RequestValidationError, _handle_validation_error)
    app.add_exception_handler(HTTPException, _handle_framework_error)
    app.add_exception_handler(Exception, _handle_unexpected_error)


async def _handle_application_error(request: Request, error: ApplicationError) -> JSONResponse:
    return _refuse(request, error.status_code, error.code, error.message, error.response_headers)


async def _handle_validation_error(request: Request, error: RequestValidationError) -> JSONResponse:
    """Answer a badly shaped request like any other invalid request, naming the bad fields."""

    # Only the place and the problem are used. The value sent may be personal data.
    problems = "; ".join(
        f"{'.'.join(str(part) for part in problem['loc'])}: {problem['msg']}"
        for problem in error.errors()
    )

    return await _handle_application_error(request, InvalidRequestError(problems))


async def _handle_framework_error(request: Request, error: HTTPException) -> JSONResponse:
    """Give the framework's own errors, such as an unknown path, the same response shape."""

    code = HTTPStatus(error.status_code).phrase.lower().replace(" ", "_")

    return _refuse(request, error.status_code, code, str(error.detail), error.headers)


async def _handle_unexpected_error(request: Request, error: Exception) -> JSONResponse:
    """Log everything about a bug, and tell the caller nothing about it."""

    application_logger.error(
        "Request failed unexpectedly",
        method=request.method,
        path=request.url.path,
        exc_info=error,
    )

    return JSONResponse({"error": "internal_error"}, status_code=500)


def _refuse(
    request: Request, status_code: int, code: str, message: str, headers: dict[str, str] | None
) -> JSONResponse:
    # The path is logged without its query string, where a caller may have put a secret.
    application_logger.warning(
        "Request refused",
        method=request.method,
        path=request.url.path,
        status_code=status_code,
        error_code=code,
        reason=message,
    )

    return JSONResponse(
        {"error": code, "message": message}, status_code=status_code, headers=headers
    )
