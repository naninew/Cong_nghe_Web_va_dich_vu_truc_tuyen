"""
Seed 3 isolated test accounts with rich, realistic study progress, revlog history,
per-deck goals, quiz sessions, and knowledge network clusters.

Accounts created (idempotent):
  1. hocvien1 / Memora@123  (FSRS-5, Tiếng Nhật Tổng Hợp N1-N5 + rich progress + KN)
  2. hocvien2 / Memora@123  (Anki SM-2, 600 câu GPLX B2 + 250 câu GPLX A/A1 + progress)
  3. hocvien3 / Memora@123  (FSRS-5, Bộ thẻ Giao tiếp nhỏ riêng tư để kiểm chứng cô lập)

Run:
    python backend/scripts/seed_multi_user_mock.py
"""

import asyncio
import hashlib
import os
import random
import sys
import uuid
from datetime import datetime, timedelta, date
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import numpy as np
from sqlalchemy import select, delete

from app.core.security import hash_password
from app.db.session import AsyncSessionLocal, Base, engine
from app.main import _ensure_schema_columns, _ensure_vector_extension, _ensure_vector_schema
from app.models.card import Card, Note, Revlog
from app.models.deck import Deck, DeckConfig, DailyDeckProgress
from app.models.game import GameSession, GameSessionAnswer
from app.models.knowledge import CardEmbedding, KnowledgeEdge, KnowledgeNetwork
from app.models.notetype import Notetype, NotetypeField, NotetypeTemplate
from app.models.user import User
from app.services.import_service import ImportService
from app.services.kn.embedding import EmbeddingService
from app.services.kn.graph_service import KnowledgeNetworkService
from app.services.study_service import StudyService

DATASETS_DIR = (
    ROOT_DIR / "Anki_format_datasets"
    if (ROOT_DIR / "Anki_format_datasets").exists()
    else Path("/Anki_format_datasets")
)
DEFAULT_PW = "Memora@123"


def _install_deterministic_kn_embedder():
    """Install a cluster-aware deterministic embedder so KN seeding works offline too."""
    service = EmbeddingService.instance()
    clusters = 8

    async def encode_texts(texts):
        vectors = []
        for text in texts:
            head = text.split("|")[0].strip().lower()
            digest = int(hashlib.md5((head or "0").encode("utf-8")).hexdigest()[:8], 16)
            cluster = digest % clusters
            base = np.zeros(1024, dtype=np.float32)
            base[cluster * 12 : cluster * 12 + 12] = 1.0
            rng = np.random.default_rng(int(hashlib.md5(text.encode("utf-8")).hexdigest()[:8], 16))
            vec = base + 0.06 * rng.standard_normal(1024).astype(np.float32)
            vec /= np.linalg.norm(vec)
            vectors.append(vec)
        return np.asarray(vectors, dtype=np.float32)

    service.encode_texts = encode_texts  # type: ignore[assignment]
    return service


async def _ensure_user(
    db,
    username: str,
    display_name: str,
    email: str,
    scheduler: str,
    daily_goal: int,
    xp: int,
    streak_days: int,
    avatar_url: str,
) -> User:
    _, today_days, _ = StudyService.get_day_timing()
    study_day = date(1970, 1, 1) + timedelta(days=today_days)

    user = (await db.execute(select(User).where(User.username == username))).scalars().first()
    if user is None:
        user = User(
            username=username,
            email=email,
            password_hash=hash_password(DEFAULT_PW),
            display_name=display_name,
            avatar_url=avatar_url,
            role="user",
            xp=xp,
            streak_days=streak_days,
            daily_goal=daily_goal,
            preferred_scheduler=scheduler,
            last_study_date=study_day,
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)
    else:
        user.password_hash = hash_password(DEFAULT_PW)
        user.preferred_scheduler = scheduler
        user.daily_goal = daily_goal
        user.xp = max(user.xp, xp)
        user.streak_days = max(user.streak_days, streak_days)
        user.last_study_date = study_day
        await db.commit()
        await db.refresh(user)
    return user


async def _seed_progress_on_cards(
    db,
    user: User,
    deck: Deck,
    sample_size: int = 80,
    fsrs_enabled: bool = True,
):
    """Apply varied realistic SRS states & 14-day revlogs on a subset of cards."""
    existing_revlogs = (
        await db.execute(select(Revlog.id).where(Revlog.user_id == user.id).limit(1))
    ).scalars().first()
    if existing_revlogs is not None:
        return

    now_ts, today_days, _ = StudyService.get_day_timing()
    cards = (
        await db.execute(
            select(Card)
            .where(Card.user_id == user.id, Card.deck_id == deck.id)
            .order_by(Card.id)
            .limit(sample_size)
        )
    ).scalars().all()
    if not cards:
        return

    rng = random.Random(42 + len(user.username or ""))
    now_dt = datetime.utcnow()

    for idx, c in enumerate(cards):
        if idx < 15:
            # Mature / well-known cards
            c.type = 2
            c.queue = 2
            c.ivl = rng.randint(25, 75)
            c.due = today_days + rng.randint(3, 25)
            c.reps = rng.randint(4, 9)
            c.lapses = 0
            c.factor = 2600
            if fsrs_enabled:
                c.fsrs_stability = float(c.ivl)
                c.fsrs_difficulty = 4.2
        elif idx < 30:
            # Due today cards
            c.type = 2
            c.queue = 2
            c.ivl = rng.randint(5, 18)
            c.due = today_days - rng.randint(0, 2)
            c.reps = rng.randint(2, 5)
            c.lapses = 0
            c.factor = 2450
            if fsrs_enabled:
                c.fsrs_stability = float(c.ivl)
                c.fsrs_difficulty = 5.1
        elif idx < 42:
            # Weak / lapsed cards
            c.type = 2
            c.queue = 2
            c.ivl = rng.randint(1, 4)
            c.due = today_days
            c.reps = rng.randint(4, 8)
            c.lapses = rng.randint(1, 4)
            c.factor = 1750
            c.flags = 1 if idx % 2 == 0 else 0
            if fsrs_enabled:
                c.fsrs_stability = 1.8
                c.fsrs_difficulty = 7.8
        elif idx < 52:
            # Currently in learning queue
            c.type = 1
            c.queue = 1
            c.due = now_ts - 60
            c.ivl = 0
            c.reps = 1
            c.left = 1001
        else:
            continue

        # Create realistic revlogs spread across the past 14 days
        days_ago = idx % 14
        rev_dt = now_dt - timedelta(days=days_ago, hours=rng.randint(0, 5))
        rating = 1 if (30 <= idx < 42) else rng.choice([3, 3, 4, 2])
        db.add(
            Revlog(
                user_id=user.id,
                card_id=c.id,
                rating=rating,
                new_ivl=c.ivl,
                last_ivl=max(0, c.ivl - 2),
                factor=c.factor,
                time_taken_ms=rng.randint(1400, 6500),
                review_type=1 if c.type == 2 else 0,
                created_at=rev_dt,
            )
        )

    db.add(
        DailyDeckProgress(
            user_id=user.id,
            deck_id=deck.id,
            day_num=today_days,
            extra_new_quota=0,
            extra_review_quota=0,
            study_time_ms=420_000,
        )
    )
    await db.commit()


async def _create_custom_deck(
    db,
    user: User,
    deck_name: str,
    description: str,
    pairs: list[tuple[str, str, str]],
) -> Deck:
    existing = (
        await db.execute(select(Deck).where(Deck.user_id == user.id, Deck.name == deck_name))
    ).scalars().first()
    if existing:
        return existing

    cfg = DeckConfig(
        user_id=user.id,
        name=f"{deck_name} - Cài đặt",
        new_per_day=10,
        reviews_per_day=50,
        fsrs_enabled=(user.preferred_scheduler == "fsrs"),
    )
    db.add(cfg)
    await db.flush()

    deck_id = int(str(uuid.uuid4().int)[:13])
    deck = Deck(
        id=deck_id,
        user_id=user.id,
        config_id=cfg.id,
        name=deck_name,
        description=description,
    )
    db.add(deck)

    nt_id = int(str(uuid.uuid4().int)[:13])
    nt = Notetype(
        id=nt_id,
        user_id=user.id,
        name="Cơ bản (Từ vựng - Nghĩa - Ví dụ)",
        css="",
    )
    db.add(nt)
    for ord_idx, fname in enumerate(["Từ vựng", "Nghĩa tiếng Việt", "Ví dụ"]):
        db.add(NotetypeField(notetype_id=nt_id, name=fname, ord=ord_idx))
    db.add(
        NotetypeTemplate(
            notetype_id=nt_id,
            name="Thẻ 1",
            ord=0,
            qfmt="{{Từ vựng}}",
            afmt="{{FrontSide}}<hr id=answer>{{Nghĩa tiếng Việt}}<br><small>{{Ví dụ}}</small>",
        )
    )
    await db.flush()

    for front, back, ex in pairs:
        nid = int(str(uuid.uuid4().int)[:13])
        cid = int(str(uuid.uuid4().int)[:13])
        db.add(
            Note(
                id=nid,
                user_id=user.id,
                notetype_id=nt_id,
                guid=str(uuid.uuid4()),
                fields=[front, back, ex],
                tags=["giao_tiep"],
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
    return deck


async def seed_all() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(_ensure_vector_extension)
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(_ensure_schema_columns)
        await conn.run_sync(_ensure_vector_schema)

    async with AsyncSessionLocal() as db:
        # Account 1: Tiếng Nhật + FSRS-5 + Rich Progress + Knowledge Network
        u1 = await _ensure_user(
            db,
            username="hocvien1",
            display_name="Nguyễn Minh An",
            email="hocvien1@memora.local",
            scheduler="fsrs",
            daily_goal=50,
            xp=680,
            streak_days=7,
            avatar_url="https://images.unsplash.com/photo-1535713875002-d1d0cf377fde?w=150",
        )
        jp_apkg = DATASETS_DIR / "Tieng_Nhat_Tong_hop_N1_to_N5.apkg"
        if jp_apkg.exists():
            has_decks = (
                await db.execute(select(Deck.id).where(Deck.user_id == u1.id).limit(1))
            ).scalars().first()
            if not has_decks:
                print(f"[hocvien1] Importing {jp_apkg.name}...")
                await ImportService.process_apkg_import(str(jp_apkg), u1.id, "seed_u1_jp", db)

        # Pick N5 Vocab subdeck for progress & KN
        target_jp = (
            await db.execute(
                select(Deck).where(Deck.user_id == u1.id, Deck.name.like("%Từ vựng::N5%"))
            )
        ).scalars().first() or (
            await db.execute(select(Deck).where(Deck.user_id == u1.id).limit(1))
        ).scalars().first()
        if target_jp:
            cfg1 = DeckConfig(
                user_id=u1.id,
                name="Tiếng Nhật N5 - Mục tiêu riêng",
                new_per_day=15,
                reviews_per_day=120,
                fsrs_enabled=True,
            )
            if not target_jp.config_id:
                db.add(cfg1)
                await db.flush()
                target_jp.config_id = cfg1.id
                await db.commit()
            await _seed_progress_on_cards(db, u1, target_jp, sample_size=120, fsrs_enabled=True)

            # Seed clean Knowledge Network for a manageable subdeck (Ngữ pháp N5)
            kn_deck = (
                await db.execute(
                    select(Deck).where(Deck.user_id == u1.id, Deck.name.like("%Ngữ pháp::N5%"))
                )
            ).scalars().first() or target_jp
            has_kn = (
                await db.execute(
                    select(KnowledgeNetwork.id).where(
                        KnowledgeNetwork.user_id == u1.id,
                        KnowledgeNetwork.deck_id == kn_deck.id,
                    )
                )
            ).scalars().first()
            if not has_kn:
                print(f"[hocvien1] Building Knowledge Network for {kn_deck.name}...")
                _install_deterministic_kn_embedder()
                await KnowledgeNetworkService.start_build_job(db, u1.id, kn_deck.id)
                await KnowledgeNetworkService.build_deck_network(db, u1.id, kn_deck.id, "seed_kn_u1")

        # Account 2: GPLX A1 & B2 + Anki SM-2 + Progress + Quiz history
        u2 = await _ensure_user(
            db,
            username="hocvien2",
            display_name="Trần Bảo Ngọc",
            email="hocvien2@memora.local",
            scheduler="sm2",
            daily_goal=30,
            xp=340,
            streak_days=4,
            avatar_url="https://images.unsplash.com/photo-1580489944761-15a19d654956?w=150",
        )
        gplx_b2 = DATASETS_DIR / "600-cau-trac-nghiem-gplx-b-2025-new-format.apkg"
        gplx_a1 = DATASETS_DIR / "250 câu GPLX hạng A, A1.apkg"
        has_u2_decks = (
            await db.execute(select(Deck.id).where(Deck.user_id == u2.id).limit(1))
        ).scalars().first()
        if not has_u2_decks:
            if gplx_b2.exists():
                print(f"[hocvien2] Importing {gplx_b2.name}...")
                await ImportService.process_apkg_import(str(gplx_b2), u2.id, "seed_u2_b2", db)
            if gplx_a1.exists():
                print(f"[hocvien2] Importing {gplx_a1.name}...")
                await ImportService.process_apkg_import(str(gplx_a1), u2.id, "seed_u2_a1", db)

        target_b2 = (
            await db.execute(
                select(Deck).where(Deck.user_id == u2.id, Deck.name.like("%GPLX B2%"))
            )
        ).scalars().first() or (
            await db.execute(select(Deck).where(Deck.user_id == u2.id).limit(1))
        ).scalars().first()
        if target_b2:
            await _seed_progress_on_cards(db, u2, target_b2, sample_size=90, fsrs_enabled=False)

        # Account 3: Small isolated private deck (FSRS-5)
        u3 = await _ensure_user(
            db,
            username="hocvien3",
            display_name="Lê Hoàng Nam",
            email="hocvien3@memora.local",
            scheduler="fsrs",
            daily_goal=20,
            xp=45,
            streak_days=1,
            avatar_url="https://images.unsplash.com/photo-1492562080023-ab3db95bfbce?w=150",
        )
        d3 = await _create_custom_deck(
            db,
            u3,
            "Tiếng Anh Giao Tiếp::Cơ bản",
            "Bộ thẻ riêng của học viên 3 dùng để kiểm chứng cô lập dữ liệu.",
            [
                ("Break the ice", "Phá vỡ sự ngại ngùng ban đầu", "He told a joke to break the ice."),
                ("Call it a day", "Kết thúc công việc trong ngày", "Let's call it a day and go home."),
                ("Piece of cake", "Dễ như ăn bánh", "That exam was a piece of cake."),
                ("Under the weather", "Cảm thấy hơi mệt, không khỏe", "I am feeling a bit under the weather today."),
                ("Hit the books", "Bắt đầu học tập chăm chỉ", "I have to hit the books for the final test."),
                ("Once in a blue moon", "Rất hiếm khi xảy ra", "We meet once in a blue moon."),
                ("Spill the beans", "Tiết lộ bí mật", "Don't spill the beans about the surprise party."),
                ("Bite the bullet", "Cắn răng chịu đựng để làm việc khó", "I decided to bite the bullet and finish it."),
            ],
        )
        await _seed_progress_on_cards(db, u3, d3, sample_size=4, fsrs_enabled=True)

        print("Seeded 3 independent accounts successfully:")
        print(f"  1) hocvien1 / {DEFAULT_PW} (FSRS-5, Tiếng Nhật + KN)")
        print(f"  2) hocvien2 / {DEFAULT_PW} (Anki SM-2, GPLX A1 & B2)")
        print(f"  3) hocvien3 / {DEFAULT_PW} (FSRS-5, Bộ thẻ riêng cô lập)")


if __name__ == "__main__":
    asyncio.run(seed_all())
