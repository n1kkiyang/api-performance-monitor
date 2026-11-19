"""Password protection for the whole site (HTTP Basic Auth).

When a request arrives without the right username/password, we answer
"401 Unauthorized" plus a special header. The browser then shows its own
login box, remembers what you typed, and sends it with every later request,
including the React app's API calls. So no login page is needed.
"""

import base64
import secrets

from fastapi import Request
from fastapi.responses import PlainTextResponse

from app.config import settings

# These paths stay open so the wake-up service can reach them.
# /health reveals nothing private.
PUBLIC_PATHS = {"/health"}


def _credentials_ok(header: str | None) -> bool:
    if not header or not header.startswith("Basic "):
        return False
    try:
        decoded = base64.b64decode(header.removeprefix("Basic ")).decode()
        username, _, password = decoded.partition(":")
    except ValueError:
        return False
    # compare_digest takes the same time whether the guess is close or not,
    # so attackers can't learn the password by timing the response.
    return secrets.compare_digest(
        username.encode(), settings.dashboard_username.encode()
    ) and secrets.compare_digest(password.encode(), settings.dashboard_password.encode())


async def basic_auth_middleware(request: Request, call_next):
    """Runs before EVERY request (pages, API, /docs)."""
    if settings.dashboard_password is None or request.url.path in PUBLIC_PATHS:
        return await call_next(request)

    if _credentials_ok(request.headers.get("Authorization")):
        return await call_next(request)

    return PlainTextResponse(
        "Login required",
        status_code=401,
        headers={"WWW-Authenticate": 'Basic realm="API Performance Monitor"'},
    )
