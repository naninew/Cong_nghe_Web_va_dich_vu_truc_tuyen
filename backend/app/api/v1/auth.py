"""
Authentication Endpoints: Username/Password Registration, Login, Token Refresh, Profile.
"""

import os
import uuid
from pathlib import Path
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import update

from ...db.session import get_db
from ...models.user import User
from ...models.deck import Deck, DeckConfig
from ...schemas.user import (
    UserRegisterRequest,
    UserLoginRequest,
    UserChangePasswordRequest,
    TokenResponse,
    RefreshTokenRequest,
    UserResponse,
    UserUpdateRequest,
)
from ...core.security import (
    hash_password,
    verify_password,
    create_access_token,
    create_refresh_token,
    decode_token,
)
from ...core.deps import get_current_user
from ...core.config import settings

router = APIRouter(prefix="/auth", tags=["auth"])

DEFAULT_AVATAR = None
ALLOWED_AVATAR_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
MAX_AVATAR_BYTES = 2 * 1024 * 1024


def _issue_tokens(user: User) -> TokenResponse:
    token_data = {"sub": user.id, "username": user.username, "role": user.role}
    return TokenResponse(
        access_token=create_access_token(token_data),
        refresh_token=create_refresh_token(token_data),
        user=UserResponse.model_validate(user),
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register_account(
    req: UserRegisterRequest,
    db: AsyncSession = Depends(get_db),
):
    """Create a new user account with username and password."""
    existing_user = (
        await db.execute(select(User).where(User.username == req.username))
    ).scalars().first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Tên tài khoản đã tồn tại. Vui lòng chọn tên khác.",
        )

    if req.email:
        existing_email = (
            await db.execute(select(User).where(User.email == req.email))
        ).scalars().first()
        if existing_email:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email này đã được sử dụng cho một tài khoản khác.",
            )

    user = User(
        username=req.username,
        email=req.email,
        password_hash=hash_password(req.password),
        display_name=req.display_name.strip(),
        avatar_url=DEFAULT_AVATAR,
        role="user",
        preferred_scheduler=req.preferred_scheduler,
    )
    db.add(user)
    await db.flush()

    default_cfg = DeckConfig(
        user_id=user.id,
        name="Mặc định",
        fsrs_enabled=(req.preferred_scheduler == "fsrs"),
    )
    db.add(default_cfg)
    await db.commit()
    await db.refresh(user)

    return _issue_tokens(user)


@router.post("/login", response_model=TokenResponse)
async def login_with_password(
    req: UserLoginRequest,
    db: AsyncSession = Depends(get_db),
):
    """Authenticate an existing user using username (or email) and password."""
    identifier = req.username.strip().lower()
    user = (
        await db.execute(
            select(User).where((User.username == identifier) | (User.email == identifier))
        )
    ).scalars().first()

    if not user or not verify_password(req.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Tên tài khoản hoặc mật khẩu không chính xác.",
        )

    return _issue_tokens(user)


@router.post("/change-password")
async def change_password(
    req: UserChangePasswordRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update the authenticated user's password."""
    if not verify_password(req.current_password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Mật khẩu hiện tại không chính xác.",
        )
    user.password_hash = hash_password(req.new_password)
    await db.commit()
    return {"success": True, "message": "Đổi mật khẩu thành công."}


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
            detail="Refresh token không hợp lệ hoặc đã hết hạn.",
        )

    user_id = payload.get("sub")
    user = (await db.execute(select(User).where(User.id == user_id))).scalars().first()
    if not user:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài khoản.")

    new_token = create_access_token({"sub": user.id, "username": user.username, "role": user.role})
    return {"access_token": new_token, "token_type": "bearer"}


@router.get("/me", response_model=UserResponse)
async def get_current_user_profile(
    user: User = Depends(get_current_user),
):
    """Get authenticated user profile."""
    return UserResponse.model_validate(user)


@router.put("/me", response_model=UserResponse)
async def update_current_user_profile(
    req: UserUpdateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update profile, daily goal, and SRS scheduler preferences for the authenticated user."""
    if req.display_name is not None and req.display_name.strip():
        user.display_name = req.display_name.strip()

    if req.email is not None:
        clean_email = req.email.strip().lower() or None
        if clean_email and clean_email != user.email:
            dup = (
                await db.execute(
                    select(User).where(User.email == clean_email, User.id != user.id)
                )
            ).scalars().first()
            if dup:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Email này đã được sử dụng cho tài khoản khác.",
                )
        user.email = clean_email

    if req.avatar_url is not None:
        user.avatar_url = req.avatar_url.strip() or None

    if req.daily_goal is not None:
        if req.daily_goal < 1 or req.daily_goal > 500:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Mục tiêu hàng ngày phải nằm trong khoảng từ 1 đến 500 thẻ.",
            )
        user.daily_goal = req.daily_goal

    if req.preferred_scheduler is not None:
        user.preferred_scheduler = req.preferred_scheduler
        if req.apply_scheduler_to_all_decks:
            fsrs_flag = req.preferred_scheduler == "fsrs"
            await db.execute(
                update(DeckConfig)
                .where(DeckConfig.user_id == user.id)
                .values(fsrs_enabled=fsrs_flag)
            )
            # Ensure decks without a dedicated config get a synced default preset
            unconfigured_decks = (
                await db.execute(
                    select(Deck).where(Deck.user_id == user.id, Deck.config_id.is_(None))
                )
            ).scalars().all()
            if unconfigured_decks:
                default_cfg = (
                    await db.execute(
                        select(DeckConfig).where(DeckConfig.user_id == user.id).limit(1)
                    )
                ).scalars().first()
                if not default_cfg:
                    default_cfg = DeckConfig(
                        user_id=user.id,
                        name="Mặc định",
                        fsrs_enabled=fsrs_flag,
                    )
                    db.add(default_cfg)
                    await db.flush()
                for d in unconfigured_decks:
                    d.config_id = default_cfg.id

    await db.commit()
    await db.refresh(user)
    return UserResponse.model_validate(user)


@router.post("/avatar", response_model=UserResponse)
async def upload_user_avatar(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Upload a profile avatar image (max 2MB) and store it in shared media storage."""
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_AVATAR_EXTS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Định dạng ảnh không hỗ trợ. Vui lòng chọn PNG, JPG, WEBP hoặc GIF.",
        )

    content = await file.read()
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Tệp ảnh rỗng.",
        )
    if len(content) > MAX_AVATAR_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Dung lượng ảnh vượt quá 2MB.",
        )

    avatars_dir = os.path.join(settings.MEDIA_DIR, "avatars")
    os.makedirs(avatars_dir, exist_ok=True)

    # Remove old locally uploaded avatar if present
    if user.avatar_url and user.avatar_url.startswith("/media/avatars/"):
        old_name = Path(user.avatar_url).name
        old_path = os.path.join(avatars_dir, old_name)
        if os.path.isfile(old_path):
            try:
                os.remove(old_path)
            except OSError:
                pass

    filename = f"{user.id}_{uuid.uuid4().hex[:8]}{ext}"
    save_path = os.path.join(avatars_dir, filename)
    with open(save_path, "wb") as out_file:
        out_file.write(content)

    user.avatar_url = f"/media/avatars/{filename}"
    await db.commit()
    await db.refresh(user)
    return UserResponse.model_validate(user)
