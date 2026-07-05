from secrets import compare_digest

from fastapi import Header, HTTPException, status

from .config import settings
from .redis_client import get_redis

_BEARER_PREFIX = "Bearer "


async def require_api_key(authorization: str | None = Header(default=None)) -> None:
    """Require Authorization: Bearer <key> without exposing submitted credentials."""
    if not authorization or not authorization.startswith(_BEARER_PREFIX):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing bearer token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = authorization[len(_BEARER_PREFIX) :].strip()
    if not compare_digest(token, settings.api_key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid bearer token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        if get_redis().hit_rate_limit(token, settings.rate_limit_per_minute):
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Rate limit exceeded")
    except HTTPException:
        raise
    except Exception:
        # Redis should not make authenticated MVP endpoints unavailable.
        return


async def require_admin_token(x_admin_token: str | None = Header(default=None)) -> None:
    """Require a separate admin token for destructive/admin-only operations."""
    if not x_admin_token or not compare_digest(x_admin_token.strip(), settings.admin_token):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin authorization required")
