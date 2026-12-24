"""The errors the application raises on purpose.

Code raises one of these and stops. The global exception handler turns it into the response.
"""


class ApplicationError(Exception):
    """Base of every expected error.

    `message` is shown to the caller, so it must never hold a secret or another customer's data.
    """

    status_code: int
    code: str
    response_headers: dict[str, str] | None = None

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class InvalidRequestError(ApplicationError):
    status_code = 422
    code = "invalid_request"


class UnknownTenantError(ApplicationError):
    status_code = 422
    code = "unknown_tenant"


class NotFoundError(ApplicationError):
    status_code = 404
    code = "not_found"


class ConflictError(ApplicationError):
    status_code = 409
    code = "conflict"


class UnauthorizedError(ApplicationError):
    status_code = 401
    code = "unauthorized"
