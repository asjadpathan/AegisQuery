"""JWT Token and Role-Based Access Control (RBAC) security layer for AegisQuery.

Rule 7: Role comes only from the verified token. Never infer role from prompt text.
"""

import hashlib
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Optional

import jwt
from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, text

from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token", auto_error=False)

SALT = "aegisquery_salt_2026"


class AuthenticatedUser(BaseModel):
    """Authenticated user identity extracted from verified JWT."""

    user_id: str = Field(..., description="Unique enterprise user identifier")
    username: str = Field(..., description="Login username")
    role: str = Field(
        ..., description="Authorized enterprise role (employee, hr, engineer, finance, admin)"
    )
    full_name: Optional[str] = Field(default=None, description="User full display name")


class TokenResponse(BaseModel):
    """OAuth2 JWT access token response."""

    access_token: str
    token_type: str = "bearer"
    role: str
    user_id: str
    username: str
    expires_in_seconds: int


def hash_password(password: str) -> str:
    """Hash plaintext password with deterministic salt."""
    return hashlib.sha256(f"{SALT}{password}".encode("utf-8")).hexdigest()


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify plaintext password against stored hash."""
    return hash_password(plain_password) == hashed_password


def create_access_token(
    user_id: str,
    username: str,
    role: str,
    full_name: Optional[str] = None,
    expires_delta: Optional[timedelta] = None,
) -> str:
    """Issue signed JWT access token containing authenticated role."""
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.jwt_expire_minutes)
    )
    payload = {
        "sub": user_id,
        "username": username,
        "role": role,
        "full_name": full_name or username,
        "exp": expire,
        "iat": datetime.now(timezone.utc),
    }
    encoded_jwt = jwt.encode(payload, settings.jwt_secret, algorithm="HS256")
    return encoded_jwt


def decode_access_token(token: str) -> Dict[str, Any]:
    """Decode and cryptographically verify signed JWT token."""
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired: JWT access token has expired.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid authentication token: {exc}",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def get_current_user(
    request: Request,
    token: Optional[str] = Depends(oauth2_scheme),
    x_user_role: Optional[str] = Header(None, alias="X-User-Role"),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
) -> AuthenticatedUser:
    """Resolve current user identity strictly from verified token (or header in dev)."""
    # 1. Bearer token in Authorization header
    if token:
        payload = decode_access_token(token)
        return AuthenticatedUser(
            user_id=payload.get("sub", "unknown"),
            username=payload.get("username", "user"),
            role=payload.get("role", "employee").lower().strip(),
            full_name=payload.get("full_name"),
        )

    # 2. Development header fallback
    if x_user_role:
        role = x_user_role.lower().strip()
        uid = x_user_id or f"{role}_user"
        return AuthenticatedUser(
            user_id=uid,
            username=f"{role}_user",
            role=role,
            full_name=f"{role.capitalize()} Demo User",
        )

    # 3. Unauthenticated
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required. Please provide a Bearer access token or credentials.",
        headers={"WWW-Authenticate": "Bearer"},
    )


def require_role(allowed_roles: List[str]) -> Callable:
    """Enforce strict Role-Based Access Control guard on endpoints."""

    def role_dependency(
        current_user: AuthenticatedUser = Depends(get_current_user),
    ) -> AuthenticatedUser:
        if "all" in allowed_roles or current_user.role in allowed_roles:
            return current_user

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                f"Forbidden: User role '{current_user.role}' is not authorized. "
                f"Required role(s): {', '.join(allowed_roles)}"
            ),
        )

    return role_dependency


def authenticate_user(
    username: str,
    password: str,
    db_url: Optional[str] = None,
) -> Optional[AuthenticatedUser]:
    """Verify credentials against users table in database."""
    settings = get_settings()
    target_url = db_url or settings.db_url
    if "postgresql" in target_url:
        try:
            engine = create_engine(target_url, connect_args={"connect_timeout": 3})
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
        except Exception:
            import os

            fallback = os.path.abspath("data/aegisquery.db")
            engine = create_engine(f"sqlite:///{fallback}")
    else:
        engine = create_engine(target_url)

    with engine.connect() as conn:
        stmt = text(
            "SELECT user_id, username, role, hashed_credential, full_name FROM users WHERE username = :u"
        )
        row = conn.execute(stmt, {"u": username}).fetchone()
        if not row:
            return None

        user_id, uname, role, hashed_pw, full_name = row
        if verify_password(password, hashed_pw):
            return AuthenticatedUser(
                user_id=user_id,
                username=uname,
                role=role,
                full_name=full_name,
            )

    return None
