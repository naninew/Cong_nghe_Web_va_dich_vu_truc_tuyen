"""
Authentication Endpoints: CAPTCHA, Register, Login, Token Refresh, Password Change, and Profile.
"""

import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from ...core.captcha import generate_captcha, verify_captcha
from ...core.deps import get_current_user
from ...core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from ...db.session import get_db
from ...models.deck import Deck
from ...models.notetype import Notetype, NotetypeField, NotetypeTemplate
from ...models.user import User
from ...schemas.user import (
    CaptchaResponse,
    ChangePasswordRequest,
    LoginRequest,
    RefreshTokenRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
    UserUpdateRequest,
)

router = APIRouter(prefix="/auth", tags=["auth"])

DEFAULT_BASIC_CSS = (
    ".card {\n"
    "  font-family: arial;\n"
    "  font-size: 20px;\n"
    "  text-align: center;\n"
    "  color: black;\n"
    "  background-color: white;\n"
    "}\n"
)


async def _initialize_user_workspace(db: AsyncSession, user_id: str) -> None:
    """Provision a starter 'Default' deck and 'Basic' notetype for a newly registered user."""
    default_deck = Deck(
        id=int(str(uuid.uuid4().int)[:13]),
        user_id=user_id,
        name="Default",
        description="Default starter flashcard deck",
    )
    db.add(default_deck)

    basic_notetype_id = int(str(uuid.uuid4().int)[:13])
    basic_notetype = Notetype(
        id=basic_notetype_id,
        user_id=user_id,
        name="Basic",
        css=DEFAULT_BASIC_CSS,
    )
    db.add(basic_notetype)
    await db.flush()

    db.add_all(
        [
            NotetypeField(notetype_id=basic_notetype_id, name="Front", ord=0),
            NotetypeField(notetype_id=basic_notetype_id, name="Back", ord=1),
            NotetypeTemplate(
                notetype_id=basic_notetype_id,
                name="Card 1",
                ord=0,
                qfmt="{{Front}}",
                afmt="{{FrontSide}}\n\n<hr id=answer>\n\n{{Back}}",
            ),
        ]
    )


@router.get("/captcha", response_model=CaptchaResponse)
async def get_auth_captcha():
    """Generate a new image CAPTCHA challenge for registration or login."""
    return CaptchaResponse(**generate_captcha())


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register_user(
    req: RegisterRequest,
    db: AsyncSession = Depends(get_db),
):
    """Register a new user account with username, email, password, and CAPTCHA."""
    if not verify_captcha(req.captcha_token, req.captcha_code):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired CAPTCHA code.",
        )

    normalized_username = req.username.strip()
    normalized_email = req.email.strip().lower()

    # Check if email or username already exists (case-insensitive)
    stmt = select(User).where(
        or_(
            func.lower(User.email) == normalized_email,
            func.lower(User.username) == normalized_username.lower(),
        )
    )
    result = await db.execute(stmt)
    existing_user = result.scalars().first()

    if existing_user:
        if existing_user.email.lower() == normalized_email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email is already registered.",
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username is already taken.",
        )

    display_name = (
        req.display_name.strip()
        if req.display_name and req.display_name.strip()
        else normalized_username
    )

    user = User(
        username=normalized_username,
        email=normalized_email,
        password_hash=hash_password(req.password),
        display_name=display_name,
        role="user",
    )
    db.add(user)
    await db.flush()

    # Initialize default deck and Basic notetype so the user can create cards right away
    await _initialize_user_workspace(db, user.id)

    await db.commit()
    await db.refresh(user)

    token_data = {"sub": user.id, "email": user.email, "role": user.role}
    access_token = create_access_token(token_data)
    refresh_token = create_refresh_token(token_data)

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user=UserResponse.model_validate(user),
    )


@router.post("/login", response_model=TokenResponse)
async def login_user(
    req: LoginRequest,
    db: AsyncSession = Depends(get_db),
):
    """Authenticate a user using either username or email, password, and CAPTCHA."""
    if not verify_captcha(req.captcha_token, req.captcha_code):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired CAPTCHA code.",
        )

    identifier = req.identifier.strip().lower()

    stmt = select(User).where(
        or_(
            func.lower(User.email) == identifier,
            func.lower(User.username) == identifier,
        )
    )
    result = await db.execute(stmt)
    user = result.scalars().first()

    if not user or not user.password_hash:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username/email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not verify_password(req.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username/email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token_data = {"sub": user.id, "email": user.email, "role": user.role}
    access_token = create_access_token(token_data)
    refresh_token = create_refresh_token(token_data)

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user=UserResponse.model_validate(user),
    )


@router.post("/refresh")
async def refresh_access_token(
    req: RefreshTokenRequest,
    db: AsyncSession = Depends(get_db),
):
    """Generate a new access token using a valid refresh token."""
    payload = decode_token(req.refresh_token)
    if not payload or payload.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = payload.get("sub")
    stmt = select(User).where(User.id == user_id)
    res = await db.execute(stmt)
    user = res.scalars().first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )

    new_token = create_access_token({"sub": user.id, "email": user.email, "role": user.role})
    return {"access_token": new_token, "token_type": "bearer"}


@router.get("/me", response_model=UserResponse)
async def get_current_user_profile(
    user: User = Depends(get_current_user),
):
    """Get the authenticated user's profile."""
    return UserResponse.model_validate(user)


@router.put("/me", response_model=UserResponse)
async def update_current_user_profile(
    req: UserUpdateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update profile information for the authenticated user."""
    if req.username is not None:
        normalized_username = req.username.strip()
        if normalized_username.lower() != (user.username or "").lower():
            stmt = select(User).where(
                func.lower(User.username) == normalized_username.lower(),
                User.id != user.id,
            )
            existing = (await db.execute(stmt)).scalars().first()
            if existing:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Username is already taken.",
                )
        user.username = normalized_username

    if req.display_name is not None and req.display_name.strip():
        user.display_name = req.display_name.strip()
    if req.avatar_url is not None:
        user.avatar_url = req.avatar_url
    if req.daily_goal is not None:
        user.daily_goal = req.daily_goal

    await db.commit()
    await db.refresh(user)
    return UserResponse.model_validate(user)


@router.post("/change-password")
async def change_password(
    req: ChangePasswordRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Change the password for the authenticated user."""
    if not user.password_hash:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This account does not have a local password configured.",
        )

    if not verify_password(req.current_password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )

    if req.current_password == req.new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be different from the current password.",
        )

    user.password_hash = hash_password(req.new_password)
    await db.commit()
    return {"message": "Password updated successfully."}