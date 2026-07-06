from secrets import compare_digest

from fastapi import Depends, Header, HTTPException, status

from .config import settings

_BEARER_PREFIX = "Bearer "


async def require_api_key(authorization: str | None = Header(default=None)) -> None:
    """Require Authorization: Bearer <key> for Hermes Brain read endpoints."""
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


async def require_admin_token(x_admin_token: str | None = Header(default=None)) -> None:
    """Require a separate admin token for Hermes Brain write/admin endpoints."""
    if not x_admin_token or not compare_digest(x_admin_token.strip(), settings.admin_token):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin authorization required")


async def require_admin_auth(_: None = Depends(require_api_key), __: None = Depends(require_admin_token)) -> None:
    """Require both API key and admin token for write/admin operations."""
    return None
