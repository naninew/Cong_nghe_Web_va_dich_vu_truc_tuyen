"""
User Pydantic Schemas (Pydantic V2).
"""

import re
from typing import Optional
from datetime import datetime, date
from pydantic import BaseModel, ConfigDict, Field, field_validator

_USERNAME_RE = re.compile(r"^[a-zA-Z0-9_.-]{3,32}$")


class UserBase(BaseModel):
    username: Optional[str] = None
    email: Optional[str] = None
    display_name: str
    avatar_url: Optional[str] = None


class UserRegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=32)
    password: str = Field(..., min_length=6, max_length=128)
    display_name: str = Field(..., min_length=1, max_length=100)
    email: Optional[str] = Field(None, max_length=255)
    preferred_scheduler: str = Field("fsrs", pattern="^(fsrs|sm2)$")

    @field_validator("username")
    @classmethod
    def validate_username(cls, v: str) -> str:
        clean = v.strip()
        if not _USERNAME_RE.match(clean):
            raise ValueError("Tên tài khoản chỉ được gồm chữ cái, số, dấu chấm, gạch dưới hoặc gạch ngang (3–32 ký tự).")
        return clean.lower()

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        clean = v.strip().lower()
        return clean or None


class UserLoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=255)
    password: str = Field(..., min_length=1, max_length=128)


class UserChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=6, max_length=128)


class UserUpdateRequest(BaseModel):
    display_name: Optional[str] = None
    email: Optional[str] = None
    avatar_url: Optional[str] = None
    daily_goal: Optional[int] = None
    preferred_scheduler: Optional[str] = Field(None, pattern="^(fsrs|sm2)$")
    apply_scheduler_to_all_decks: bool = False


class UserResponse(UserBase):
    id: str
    role: str
    xp: int
    streak_days: int
    daily_goal: int = 50
    preferred_scheduler: str = "fsrs"
    last_study_date: Optional[date] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserResponse


class RefreshTokenRequest(BaseModel):
    refresh_token: str
