"""Route classes that check access before anything else happens.

FastAPI reads and validates the request body before it runs dependencies. A dependency would
therefore check access too late: a caller without the key could still have its body read. These
classes wrap the whole route, so a refused request goes no further.

A router uses one with `APIRouter(route_class=WebhookRoute)` or `APIRouter(route_class=AdminRoute)`.
"""

from collections.abc import Callable, Coroutine
from typing import Any

from fastapi import Request, Response
from fastapi.routing import APIRoute
from fastapi.security import HTTPBasic

from src.shared.domain.errors import UnauthorizedError
from src.shared.presentation.access_policies import AdminAccessPolicy, WebhookAccessPolicy

RouteHandler = Callable[[Request], Coroutine[Any, Any, Response]]

_read_basic_credentials = HTTPBasic(auto_error=False)


class WebhookRoute(APIRoute):
    """A route that needs the webhook key in the `X-Webhook-Key` header."""

    def get_route_handler(self) -> RouteHandler:
        handle_allowed_request = super().get_route_handler()

        async def handle_request(request: Request) -> Response:
            policy = WebhookAccessPolicy(request.app.state.settings.webhook_secret_key)

            if not policy.allows(request.headers.get("X-Webhook-Key", "")):
                raise UnauthorizedError("The X-Webhook-Key header is missing or wrong")

            return await handle_allowed_request(request)

        return handle_request


class AdminRoute(APIRoute):
    """A route that needs a person's name and an admin password, sent as HTTP Basic.

    The password of one brand is only accepted on a path that names that brand as `{tenant}`.

    The person's name is kept on `request.state.user`, so it can be written to the audit.
    """

    def get_route_handler(self) -> RouteHandler:
        handle_allowed_request = super().get_route_handler()

        async def handle_request(request: Request) -> Response:
            settings = request.app.state.settings
            policy = AdminAccessPolicy(settings.admin_password, settings.brand_admin_passwords)
            credentials = await _read_basic_credentials(request)
            tenant = request.path_params.get("tenant", "")

            if credentials is None or not policy.allows(
                credentials.username, credentials.password, tenant
            ):
                raise AdminSignInRequiredError("Sign in with your name and the admin password")

            if _comes_from_another_site(request):
                raise UnauthorizedError("Admin actions must be sent from the admin pages")

            request.state.user = credentials.username.strip()

            return await handle_allowed_request(request)

        return handle_request


def _comes_from_another_site(request: Request) -> bool:
    """Return whether another website made this browser send a request that changes something.

    A browser adds the saved password to every request to this address, even when a form on
    someone else's page sends it. It also says where the request came from, in a header that
    a page cannot set. Tools such as curl do not send the header.
    """

    is_change = request.method not in ("GET", "HEAD")
    origin = request.headers.get("Sec-Fetch-Site", "none")

    return is_change and origin not in ("same-origin", "none")


class AdminSignInRequiredError(UnauthorizedError):
    """An unauthorized error whose response makes a browser ask for the name and password."""

    response_headers = {"WWW-Authenticate": 'Basic realm="admin"'}
