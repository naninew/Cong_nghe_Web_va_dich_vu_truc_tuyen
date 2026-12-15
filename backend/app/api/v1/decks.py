"""
Decks API Endpoints.
"""

import uuid
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ...db.session import get_db
from ...models.user import User
from ...models.deck import Deck, DeckConfig
from ...models.card import Card, Note
from ...models.notetype import Notetype, NotetypeField, NotetypeTemplate
from ...schemas.deck import (
    DeckTreeResponse,
    DeckCreateRequest,
    DeckUpdateRequest,
    DeckConfigSchema,
    DeckConfigUpdateRequest,
)
from ...services.deck_service import DeckService
from ...core.deps import get_current_user
from ...core.cache import cache_store

router = APIRouter(prefix="/decks", tags=["decks"])


@router.get("", response_model=List[DeckTreeResponse])
async def list_user_decks(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get hierarchical deck tree with real-time card counts."""
    return await DeckService.get_user_decks_tree(db, user.id)


@router.post("", response_model=DeckTreeResponse)
async def create_deck(
    req: DeckCreateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create a new flashcard deck."""
    new_deck = Deck(
        id=int(str(uuid.uuid4().int)[:13]),
        user_id=user.id,
        name=req.name,
        description=req.description,
        config_id=req.config_id,
    )
    db.add(new_deck)
    await db.commit()
    await db.refresh(new_deck)
    await cache_store.delete(f"memora:stats_overview:{user.id}")

    return DeckTreeResponse(
        id=new_deck.id,
        name=new_deck.name,
        description=new_deck.description or "",
    )


_SAMPLE_FLASHCARDS = [
    ("RESTful API", "Kiến trúc giao tiếp Web không trạng thái qua HTTP (GET, POST, PUT, DELETE)", "GET /api/v1/decks trả về JSON danh sách bộ thẻ."),
    ("JWT (JSON Web Token)", "Chuỗi token ký số tự chứa thông tin xác thực gồm Header, Payload và Signature", "Client gửi Authorization: Bearer <access_token>."),
    ("CORS (Cross-Origin Resource Sharing)", "Cơ chế trình duyệt cho phép gọi API khác domain/port thông qua header kiểm soát", "Preflight OPTIONS kiểm tra Access-Control-Allow-Origin."),
    ("Reverse Proxy (Nginx)", "Máy chủ trung gian đứng trước Backend để định tuyến, TLS và bảo vệ hệ thống", "Client chỉ giao tiếp qua cổng 80/443 của Nginx."),
    ("Load Balancing (Cân bằng tải)", "Phân phối lưu lượng đồng đều sang nhiều Backend replica bằng Round-Robin / Least-Conn", "Nginx upstream backend_cluster chia tải cho backend_1 và backend_2."),
    ("Redis Cache", "Kho lưu trữ khóa-giá trị trong RAM dùng để cache dữ liệu và đồng bộ phiên/job", "Giúp nhiều Backend stateless chia sẻ chung trạng thái job."),
    ("pgvector (Vector Database)", "Tiện ích PostgreSQL lưu vector embedding và truy vấn tương đồng cosine bằng HNSW", "Dùng để tìm nhanh các thẻ gần nghĩa trong Mạng tri thức AI."),
    ("XSS (Cross-Site Scripting)", "Lỗ hổng cho phép chèn mã JavaScript độc hại chạy trên trình duyệt người dùng", "Phòng chống bằng DOMPurify và Content-Security-Policy (CSP)."),
    ("IDOR (Insecure Direct Object Reference)", "Lỗ hổng truy cập trái phép tài nguyên của người khác qua thay đổi ID trên URL", "Backend luôn kiểm tra quyền sở hữu user_id từ JWT."),
    ("Rate Limiting (Giới hạn tần suất)", "Kỹ thuật giới hạn số request mỗi giây để chống brute-force và quá tải (trả 429)", "Nginx limit_req_zone bảo vệ API đăng nhập."),
    ("FSRS-5 (Free Spaced Repetition Scheduler)", "Thuật toán lặp lại ngắt quãng hiện đại tối ưu lịch ôn theo độ ổn định trí nhớ", "Tự động điều chỉnh khoảng cách ôn lại tùy mức độ Quên / Khó / Tốt / Dễ."),
    ("Docker Multi-stage Build", "Kỹ thuật tách giai đoạn build và runtime giúp Docker image gọn nhẹ và an toàn", "Frontend build bằng Node 20 rồi chỉ copy dist sang Nginx Alpine."),
]


@router.post("/sample", response_model=DeckTreeResponse, status_code=status.HTTP_201_CREATED)
async def create_sample_deck(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create a ready-to-study starter flashcard deck in one click for new learners."""
    deck_id = int(str(uuid.uuid4().int)[:13])
    cfg = (
        await db.execute(select(DeckConfig).where(DeckConfig.user_id == user.id).limit(1))
    ).scalars().first()
    if cfg is None:
        cfg = DeckConfig(
            user_id=user.id,
            name="Mặc định",
            fsrs_enabled=(user.preferred_scheduler == "fsrs"),
        )
        db.add(cfg)
        await db.flush()

    deck = Deck(
        id=deck_id,
        user_id=user.id,
        config_id=cfg.id,
        name="Công nghệ Web & AI",
        description="Bộ thẻ khởi đầu giúp bạn thử ngay Học thẻ, Quiz và Mạng tri thức AI.",
    )
    db.add(deck)

    nt_id = int(str(uuid.uuid4().int)[:13])
    nt = Notetype(id=nt_id, user_id=user.id, name="Memora Cơ bản", css="")
    db.add(nt)
    for ord_idx, fname in enumerate(["Thuật ngữ", "Giải nghĩa", "Ví dụ"]):
        db.add(NotetypeField(notetype_id=nt_id, name=fname, ord=ord_idx))
    db.add(
        NotetypeTemplate(
            notetype_id=nt_id,
            name="Thẻ 1",
            ord=0,
            qfmt="{{Thuật ngữ}}",
            afmt="{{FrontSide}}<hr id=answer>{{Giải nghĩa}}<br><small>{{Ví dụ}}</small>",
        )
    )
    await db.flush()

    for term, meaning, example in _SAMPLE_FLASHCARDS:
        nid = int(str(uuid.uuid4().int)[:13])
        cid = int(str(uuid.uuid4().int)[:13])
        db.add(
            Note(
                id=nid,
                user_id=user.id,
                notetype_id=nt_id,
                guid=str(uuid.uuid4()),
                fields=[term, meaning, example],
                tags=["sample", "web_tech"],
            )
        )
        db.add(
            Card(
                id=cid,
                user_id=user.id,
                note_id=nid,
                deck_id=deck_id,
                ord=0,
                type=0,
                queue=0,
                due=0,
                ivl=0,
                factor=2500,
                reps=0,
                lapses=0,
                left=0,
            )
        )

    await db.commit()
    await cache_store.delete(f"memora:stats_overview:{user.id}")

    tree = await DeckService.get_user_decks_tree(db, user.id)
    created = next((d for d in tree if d.id == deck_id), None)
    if created:
        return created
    return DeckTreeResponse(id=deck.id, name=deck.name, description=deck.description or "", total_cards=len(_SAMPLE_FLASHCARDS))


@router.get("/{deck_id}")
async def get_deck_detail(
    deck_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve details for a single deck."""
    stmt = select(Deck).where(Deck.id == deck_id, Deck.user_id == user.id)
    res = await db.execute(stmt)
    deck = res.scalars().first()
    if not deck:
        raise HTTPException(status_code=404, detail="Deck not found")

    return {
        "id": deck.id,
        "name": deck.name,
        "description": deck.description or "",
        "config_id": deck.config_id,
    }


@router.patch("/{deck_id}")
async def update_deck(
    deck_id: int,
    req: DeckUpdateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update deck name or description."""
    stmt = select(Deck).where(Deck.id == deck_id, Deck.user_id == user.id)
    res = await db.execute(stmt)
    deck = res.scalars().first()
    if not deck:
        raise HTTPException(status_code=404, detail="Deck not found")

    if req.name is not None and req.name.strip():
        old_name = deck.name
        new_name = req.name.strip()
        if new_name != old_name:
            deck.name = new_name
            old_prefix = f"{old_name}::"
            descendants = (
                await db.execute(
                    select(Deck).where(Deck.user_id == user.id, Deck.name.like(f"{old_prefix}%"))
                )
            ).scalars().all()
            for child in descendants:
                child.name = f"{new_name}::{child.name[len(old_prefix):]}"
    if req.description is not None:
        deck.description = req.description
    if req.config_id is not None:
        deck.config_id = req.config_id

    await db.commit()
    await db.refresh(deck)
    await cache_store.delete(f"memora:stats_overview:{user.id}")

    return {
        "id": deck.id,
        "name": deck.name,
        "description": deck.description or "",
        "config_id": deck.config_id,
    }


@router.post("/{deck_id}/split")
async def split_deck_hierarchy(
    deck_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Promote nested subdecks out into independent top-level decks.
    - If this deck has children, strips `<deck.name>::` from all descendants and removes the wrapper if empty.
    - If this deck is a subdeck (`Parent::Sub`), promotes it (and any descendants) to top-level.
    """
    deck = (
        await db.execute(select(Deck).where(Deck.id == deck_id, Deck.user_id == user.id))
    ).scalars().first()
    if not deck:
        raise HTTPException(status_code=404, detail="Không tìm thấy bộ thẻ.")

    prefix = f"{deck.name}::"
    descendants = (
        await db.execute(select(Deck).where(Deck.user_id == user.id, Deck.name.like(f"{prefix}%")))
    ).scalars().all()

    promoted = 0
    if descendants:
        for child in descendants:
            child.name = child.name[len(prefix):]
            promoted += 1

        direct_cards = (
            await db.execute(
                select(func.count(Card.id)).where(Card.user_id == user.id, Card.deck_id == deck.id)
            )
        ).scalar() or 0
        if direct_cards == 0:
            await db.delete(deck)
    elif "::" in deck.name:
        deck.name = deck.name.split("::")[-1]
        promoted = 1
    else:
        raise HTTPException(status_code=400, detail="Bộ thẻ này không có bộ thẻ con để tách.")

    await db.commit()
    await cache_store.delete(f"memora:stats_overview:{user.id}")
    return {"success": True, "promoted": promoted}


async def _get_owned_deck(db: AsyncSession, user: User, deck_id: int) -> Deck:
    res = await db.execute(select(Deck).where(Deck.id == deck_id, Deck.user_id == user.id))
    deck = res.scalars().first()
    if not deck:
        raise HTTPException(status_code=404, detail="Deck not found")
    return deck


async def _get_deck_config(db: AsyncSession, user: User, deck: Deck):
    if not deck.config_id:
        return None
    cfg = await db.get(DeckConfig, deck.config_id)
    return cfg if cfg and cfg.user_id == user.id else None


@router.get("/{deck_id}/config", response_model=DeckConfigSchema)
async def get_deck_config(
    deck_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Scheduling options of a deck (inherits parent or user preference when no preset yet)."""
    deck = await _get_owned_deck(db, user, deck_id)
    cfg = await _get_deck_config(db, user, deck)
    if not cfg:
        return DeckConfigSchema(fsrs_enabled=(user.preferred_scheduler == "fsrs"))
    return DeckConfigSchema.model_validate(cfg, from_attributes=True)


@router.put("/{deck_id}/config", response_model=DeckConfigSchema)
async def update_deck_config(
    deck_id: int,
    req: DeckConfigUpdateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Update a deck's scheduling options, e.g. {"fsrs_enabled": true} to switch SM-2 -> FSRS.
    Creates an options preset for the deck on first use.
    """
    deck = await _get_owned_deck(db, user, deck_id)
    cfg = await _get_deck_config(db, user, deck)
    if not cfg:
        defaults = DeckConfigSchema()
        cfg = DeckConfig(
            user_id=user.id,
            **defaults.model_dump(exclude={"id", "name"}),
            name=f"{deck.name} options",
        )
        db.add(cfg)
        await db.flush()
        deck.config_id = cfg.id

    for key, value in req.model_dump(exclude_unset=True).items():
        if value is None and key != "fsrs_params":
            continue
        setattr(cfg, key, value)

    await db.commit()
    await db.refresh(cfg)
    return DeckConfigSchema.model_validate(cfg, from_attributes=True)


@router.delete("/{deck_id}")
async def delete_deck(
    deck_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete a deck and all cards inside it."""
    stmt = select(Deck).where(Deck.id == deck_id, Deck.user_id == user.id)
    res = await db.execute(stmt)
    deck = res.scalars().first()
    if not deck:
        raise HTTPException(status_code=404, detail="Deck not found")

    await db.delete(deck)
    await db.commit()
    await cache_store.delete(f"memora:stats_overview:{user.id}")
    return {"success": True, "message": "Deck deleted successfully"}
