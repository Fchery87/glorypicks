"""Shared rate limiter and its 429 response."""

from fastapi import Request
from fastapi.responses import JSONResponse, Response
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from app.config import settings

limiter = Limiter(key_func=get_remote_address, default_limits=[settings.RATE_LIMIT_DEFAULT])


def signal_limit() -> str:
    """Read at request time so tests and config reloads take effect."""
    return settings.RATE_LIMIT_SIGNAL


def default_limit_target() -> None:
    """Stable target whose name keys the shared per-client default limit."""
    return None


class DefaultRateLimitMiddleware(BaseHTTPMiddleware):
    """Enforce RATE_LIMIT_DEFAULT on routes behind FastAPI's included routers.

    SlowAPIMiddleware skips a request when it cannot resolve the endpoint, which
    happens with this FastAPI version's router wrappers. Signal routes still get
    their own decorator limit; this middleware supplies the shared backstop.
    """

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if request.url.path == "/health":
            return await call_next(request)
        try:
            limiter._check_request_limit(request, default_limit_target, True)
        except RateLimitExceeded as exc:
            return await rate_limit_exceeded_handler(request, exc)
        return await call_next(request)


async def rate_limit_exceeded_handler(request: Request, exc: Exception) -> JSONResponse:
    """Return 429 with Retry-After derived from the exceeded window."""
    retry_after = 60
    if isinstance(exc, RateLimitExceeded) and exc.limit is not None:
        retry_after = int(exc.limit.limit.get_expiry())
    return JSONResponse(
        status_code=429,
        content={"detail": "Rate limit exceeded. Try again later.", "code": "rate_limited"},
        headers={"Retry-After": str(retry_after)},
    )
