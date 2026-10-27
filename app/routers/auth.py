"""Authentication endpoints for AegisQuery."""

import logging

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel

from app.auth.jwt import (
    AuthenticatedUser,
    TokenResponse,
    authenticate_user,
    create_access_token,
    get_current_user,
)
from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

router = APIRouter(prefix="/auth", tags=["Authentication"])


class LoginRequest(BaseModel):
    """Optional JSON login payload."""

    username: str
    password: str


@router.post("/token", response_model=TokenResponse)
async def login_for_access_token(
    request: Request,
) -> TokenResponse:
    """Issue JWT access token for authenticated persona.

    Supports both OAuth2 application/x-www-form-urlencoded and application/json requests.
    Demo accounts:
    - employee_user / demo_employee_123
    - hr_user / demo_hr_123
    - engineer_user / demo_engineer_123
    - finance_user / demo_finance_123
    - admin_user / demo_admin_123
    """
    username = None
    password = None

    # 1. Try reading as Form data (standard OAuth2)
    try:
        form = await request.form()
        username = form.get("username")
        password = form.get("password")
    except Exception:
        pass

    # 2. Try reading as JSON body
    if not username or not password:
        try:
            body = await request.json()
            username = body.get("username")
            password = body.get("password")
        except Exception:
            pass

    if not username or not password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing credentials: username and password required.",
        )

    user = authenticate_user(username=username, password=password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token = create_access_token(
        user_id=user.user_id,
        username=user.username,
        role=user.role,
        full_name=user.full_name,
    )

    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        role=user.role,
        user_id=user.user_id,
        username=user.username,
        expires_in_seconds=settings.jwt_expire_minutes * 60,
    )


@router.get("/me", response_model=AuthenticatedUser)
def get_caller_profile(
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> AuthenticatedUser:
    """Retrieve identity and authorized role for current verified token."""
    return current_user
