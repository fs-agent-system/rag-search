from secrets import compare_digest

from fastapi import Header, HTTPException, status

from .config import settings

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
