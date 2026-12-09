"""Shared FastAPI dependencies (database session and optional authentication)."""

from __future__ import annotations

import secrets

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from openflow.config import get_settings
from openflow.database import get_session
from openflow.security import hash_password, verify_password

# In-memory session tokens for remote-auth mode (cleared on restart)
_active_tokens: set[str] = set()
_admin_password_hash: str | None = None


def configure_auth() -> None:
    """Initialize password hash from OPENFLOW_ADMIN_PASSWORD if configured."""
    global _admin_password_hash
    settings = get_settings()
    if settings.admin_password:
        _admin_password_hash = hash_password(settings.admin_password)
    else:
        _admin_password_hash = None


def issue_auth_token(password: str) -> str:
    """Verify admin password and issue a random bearer token."""
    global _admin_password_hash
    settings = get_settings()
    if _admin_password_hash is None and settings.admin_password:
        configure_auth()
    if _admin_password_hash is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Remote authentication is required but OPENFLOW_ADMIN_PASSWORD is not configured.",
        )
    if not verify_password(password, _admin_password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials.")
    token = secrets.token_urlsafe(32)
    _active_tokens.add(token)
    return token


def revoke_auth_token(token: str) -> None:
    _active_tokens.discard(token)


async def require_auth(authorization: str | None = Header(default=None)) -> None:
    """Enforce Bearer token auth when OPENFLOW_AUTH_REQUIRED is true or host is non-localhost."""
    settings = get_settings()
    if not settings.effective_auth_required:
        return
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = authorization[len("Bearer ") :].strip()
    if token not in _active_tokens:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session token.",
            headers={"WWW-Authenticate": "Bearer"},
        )


DbSession = AsyncSession
AuthDep = Depends(require_auth)
SessionDep = Depends(get_session)
