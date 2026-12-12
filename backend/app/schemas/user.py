"""
User and Authentication Pydantic Schemas (Pydantic V2).
"""

from datetime import date, datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserBase(BaseModel):
    username: Optional[str] = None
    email: EmailStr
    display_name: str
    avatar_url: Optional[str] = None


class CaptchaResponse(BaseModel):
    captcha_token: str
    image_base64: str
    expires_in: int
    enabled: bool = True


class RegisterRequest(BaseModel):
    username: str = Field(
        ...,
        min_length=3,
        max_length=50,
        pattern=r"^[a-zA-Z0-9_.-]+$",
        description="Unique username (letters, numbers, underscores, dots, hyphens)",
    )
    email: EmailStr
    password: str = Field(..., min_length=6, max_length=128)
    display_name: Optional[str] = Field(None, min_length=1, max_length=255)
    captcha_token: Optional[str] = Field(None, description="Signed CAPTCHA challenge token")
    captcha_code: Optional[str] = Field(None, max_length=20, description="User-entered CAPTCHA code")


class LoginRequest(BaseModel):
    identifier: str = Field(..., min_length=1, description="Username or email address")
    password: str = Field(..., min_length=1)
    captcha_token: Optional[str] = Field(None, description="Signed CAPTCHA challenge token")
    captcha_code: Optional[str] = Field(None, max_length=20, description="User-entered CAPTCHA code")


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=6, max_length=128)


class UserUpdateRequest(BaseModel):
    username: Optional[str] = Field(
        None,
        min_length=3,
        max_length=50,
        pattern=r"^[a-zA-Z0-9_.-]+$",
    )
    display_name: Optional[str] = Field(None, min_length=1, max_length=255)
    avatar_url: Optional[str] = Field(None, max_length=1024)
    daily_goal: Optional[int] = Field(None, ge=1, le=5000)


class UserResponse(UserBase):
    id: str
    role: str
    xp: int
    streak_days: int
    daily_goal: int = 50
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