"""Authentication API routes (register, login, current user session)."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.security import create_access_token
from app.db.models import User
from app.db.session import get_db_session
from app.schemas.auth import (
    AuthSessionResponse,
    LoginRequest,
    RegisterRequest,
    UserResponse,
)
from app.services.account_service import list_user_accounts, serialize_account
from app.services.auth_service import authenticate_user, register_user

router = APIRouter(prefix="/auth", tags=["Authentication"])


async def _build_session_response(
    db: AsyncSession, user: User, token: str
) -> AuthSessionResponse:
    """Build complete auth response with user profile and isolated accounts."""
    accounts = await list_user_accounts(db, user)
    serialized = [serialize_account(acc, user.active_account_id) for acc in accounts]
    active = next((acc for acc in serialized if acc.is_selected), None)
    if active is None and serialized:
        active = serialized[0]

    return AuthSessionResponse(
        access_token=token,
        user=UserResponse.model_validate(user),
        accounts=serialized,
        active_account=active,
    )


@router.post(
    "/register",
    response_model=AuthSessionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def register(
    payload: RegisterRequest,
    db: AsyncSession = Depends(get_db_session),
) -> AuthSessionResponse:
    """Register a user and auto-provision isolated DEMO (₹10L) and LIVE slots."""
    user = await register_user(db, payload)
    token = create_access_token(subject=user.id)
    return await _build_session_response(db, user, token)


@router.post("/login", response_model=AuthSessionResponse)
async def login(
    payload: LoginRequest,
    db: AsyncSession = Depends(get_db_session),
) -> AuthSessionResponse:
    """Authenticate an existing user and return a signed JWT session."""
    user = await authenticate_user(db, payload.email, payload.password)
    token = create_access_token(subject=user.id)
    return await _build_session_response(db, user, token)


@router.get("/me", response_model=AuthSessionResponse)
async def get_me(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> AuthSessionResponse:
    """Return the authenticated user's profile and isolated account state."""
    token = create_access_token(subject=current_user.id)
    return await _build_session_response(db, current_user, token)
