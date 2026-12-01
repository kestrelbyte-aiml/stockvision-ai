"""Pydantic schemas for authentication and user session responses."""

import re
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.accounts import TradingAccountResponse

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class RegisterRequest(BaseModel):
    """Payload for new user registration."""

    email: str = Field(..., max_length=255)
    full_name: str = Field(..., min_length=2, max_length=120)
    password: str = Field(..., min_length=8, max_length=128)
    preferred_currency: str = Field(default="INR", pattern="^(INR|USD)$")

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        normalized = value.strip().lower()
        if not EMAIL_REGEX.match(normalized):
            raise ValueError("Please provide a valid email address.")
        return normalized

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return cleaned


class LoginRequest(BaseModel):
    """Payload for email/password login."""

    email: str = Field(..., max_length=255)
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class UserResponse(BaseModel):
    """Public user profile returned to authenticated clients."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    full_name: str
    preferred_currency: str
    active_account_id: Optional[str] = None
    is_active: bool
    created_at: datetime


class AuthSessionResponse(BaseModel):
    """Authenticated user session with JWT and isolated accounts."""

    access_token: str
    token_type: str = "bearer"
    user: UserResponse
    accounts: List[TradingAccountResponse]
    active_account: Optional[TradingAccountResponse] = None
