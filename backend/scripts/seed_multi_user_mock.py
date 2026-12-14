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

import argparse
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
from sqlalchemy import select, delete, update

from app.anki_core.models import ReviewType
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


async def _reorganize_jp_decks_into_jlpt_and_specialized(db, user: User):
    """Ensure freshly imported Tieng_Nhat_Tong_hop decks are split into JLPT N5..N1 & Tiếng Nhật Chuyên ngành."""
    has_jlpt_n5 = (
        await db.execute(select(Deck.id).where(Deck.user_id == user.id, Deck.name == "JLPT N5"))
    ).scalars().first()
    if has_jlpt_n5 is not None:
        return

    decks = (await db.execute(select(Deck).where(Deck.user_id == user.id))).scalars().all()
    if not decks:
        return

    by_name = {d.name: d for d in decks}
    used_ids = {d.id for d in decks}

    def _new_deck_id() -> int:
        while True:
            cid = int(str(uuid.uuid4().int)[:13])
            if cid not in used_ids:
                used_ids.add(cid)
                return cid

    async def _ensure_deck(name: str, desc: str = "") -> Deck:
        if name in by_name:
            return by_name[name]
        d = Deck(id=_new_deck_id(), user_id=user.id, name=name, description=desc)
        db.add(d)
        by_name[name] = d
        return d

    rename_roots = {
        "01. Từ vựng Tiếng Nhật": "Từ vựng Tiếng Nhật",
        "02. Ngữ pháp Tiếng Nhật": "Ngữ pháp Tiếng Nhật",
        "03. Hán tự Kanji": "Hán tự Kanji",
        "04. Tiếng Nhật Chuyên ngành": "Tiếng Nhật Chuyên ngành",
    }
    for d in list(decks):
        for old_p, new_p in rename_roots.items():
            if d.name == old_p or d.name.startswith(old_p + "::"):
                d.name = new_p + d.name[len(old_p):]
                by_name[d.name] = d

    jlpt_sources = [
        ("Từ vựng Tiếng Nhật", "Từ vựng"),
        ("Ngữ pháp Tiếng Nhật", "Ngữ pháp"),
        ("Hán tự Kanji", "Hán tự Kanji"),
    ]
    for level in ("N5", "N4", "N3", "N2", "N1"):
        await _ensure_deck(f"JLPT {level}", f"Bộ thẻ JLPT {level} gồm Từ vựng, Ngữ pháp và Hán tự Kanji")
        for old_root, sub_label in jlpt_sources:
            old_leaf = by_name.get(f"{old_root}::{level}")
            target_leaf = await _ensure_deck(f"JLPT {level}::{sub_label}")
            if old_leaf and old_leaf.id != target_leaf.id:
                await db.execute(
                    update(Card)
                    .where(Card.user_id == user.id, Card.deck_id == old_leaf.id)
                    .values(deck_id=target_leaf.id)
                )

    await _ensure_deck("Tiếng Nhật Chuyên ngành", "Từ vựng tiếng Nhật theo từng chuyên ngành")
    await db.commit()


async def seed_hocvien1_showcase_data(db, user: User, reset_progress: bool = False):
    """
    Populate realistic, multi-deck study progress, 14-day revlogs, all 5 Knowledge Network
    mastery levels, per-deck quotas, and 3 recent quiz sessions for hocvien1.
    Preserves existing decks, cards, avatar upload, and all prebuilt Knowledge Networks.
    """
    existing_revlogs = (
        await db.execute(select(Revlog.id).where(Revlog.user_id == user.id).limit(1))
    ).scalars().first()
    if existing_revlogs is not None and not reset_progress:
        return

    now_utc = datetime.utcnow()
    now_ts, today_days, day_start_dt = StudyService.get_day_timing()
    today_study_day = date(1970, 1, 1) + timedelta(days=today_days)

    # Keep user's uploaded avatar if present; update demo profile metrics cleanly.
    user.preferred_scheduler = "fsrs"
    user.daily_goal = 60
    user.xp = 2450
    user.streak_days = 14
    user.last_study_date = today_study_day

    if reset_progress:
        await db.execute(delete(GameSession).where(GameSession.user_id == user.id))
        await db.execute(delete(DailyDeckProgress).where(DailyDeckProgress.user_id == user.id))
        await db.execute(delete(Revlog).where(Revlog.user_id == user.id))
        await db.execute(
            update(Deck).where(Deck.user_id == user.id).values(config_id=None)
        )
        await db.execute(delete(DeckConfig).where(DeckConfig.user_id == user.id))
        await db.execute(
            update(Card)
            .where(Card.user_id == user.id)
            .values(
                type=0,
                queue=0,
                due=0,
                ivl=0,
                factor=2500,
                reps=0,
                lapses=0,
                left=0,
                flags=0,
                fsrs_stability=None,
                fsrs_difficulty=None,
            )
        )
        await db.flush()

    decks = (await db.execute(select(Deck).where(Deck.user_id == user.id))).scalars().all()
    decks_by_name = {d.name: d for d in decks}

    async def _attach_cfg(deck_names: list[str], cfg_name: str, new_pd: int, rev_pd: int):
        cfg = DeckConfig(
            user_id=user.id,
            name=cfg_name,
            new_per_day=new_pd,
            reviews_per_day=rev_pd,
            fsrs_enabled=True,
        )
        db.add(cfg)
        await db.flush()
        for dn in deck_names:
            dk = decks_by_name.get(dn)
            if dk:
                dk.config_id = cfg.id

    # 1) JLPT N3: Active study goals -> 20 Kanji + 20 Vocab + 10 Grammar = 50 new/day
    await _attach_cfg(["JLPT N3"], "JLPT N3 - Tổng mục tiêu", 50, 200)
    await _attach_cfg(["JLPT N3::Hán tự Kanji"], "JLPT N3 - Kanji (20/ngày)", 20, 80)
    await _attach_cfg(["JLPT N3::Từ vựng"], "JLPT N3 - Từ vựng (20/ngày)", 20, 80)
    await _attach_cfg(["JLPT N3::Ngữ pháp"], "JLPT N3 - Ngữ pháp (10/ngày)", 10, 40)

    # 2) Tiếng Nhật Chuyên ngành: Actively studying 1 topic (Cơ khí: 5 new/day), others = 0 goal
    await _attach_cfg(["Tiếng Nhật Chuyên ngành"], "Chuyên ngành - Tổng mục tiêu", 5, 30)
    await _attach_cfg(["Tiếng Nhật Chuyên ngành::Cơ khí"], "Chuyên ngành - Cơ khí (5/ngày)", 5, 30)

    # 3) Completed (~80%) N4/N5 & Untouched N1/N2 & Inactive specialized topics -> 0 goal
    inactive_decks = [
        dn for dn in decks_by_name
        if dn.startswith(("JLPT N5", "JLPT N4", "JLPT N2", "JLPT N1"))
        or (
            dn.startswith("Tiếng Nhật Chuyên ngành::")
            and dn != "Tiếng Nhật Chuyên ngành::Cơ khí"
        )
    ]
    await _attach_cfg(inactive_decks, "Chưa đặt mục tiêu / Đã hoàn thành", 0, 0)

    rng = random.Random(20261214)

    async def _ordered_cards_for_deck(dk: Deck) -> list[Card]:
        kn_card_ids = (
            await db.execute(
                select(CardEmbedding.card_id)
                .where(CardEmbedding.user_id == user.id, CardEmbedding.deck_id == dk.id)
                .order_by(CardEmbedding.id)
            )
        ).scalars().all()
        all_deck_cards = (
            await db.execute(
                select(Card)
                .where(Card.user_id == user.id, Card.deck_id == dk.id)
                .order_by(Card.id)
            )
        ).scalars().all()
        card_by_id = {c.id: c for c in all_deck_cards}
        ordered: list[Card] = []
        seen_ids: set[int] = set()
        for cid in kn_card_ids:
            if cid in card_by_id and cid not in seen_ids:
                ordered.append(card_by_id[cid])
                seen_ids.add(cid)
        for c in all_deck_cards:
            if c.id not in seen_ids:
                ordered.append(c)
                seen_ids.add(c.id)
        rng.shuffle(ordered)
        return ordered

    # N5 & N4: ~80% already mastered in the past, 0 due today, 0 weak, 0 learning
    completed_decks = [
        "JLPT N5::Từ vựng",
        "JLPT N5::Hán tự Kanji",
        "JLPT N5::Ngữ pháp",
        "JLPT N4::Từ vựng",
        "JLPT N4::Hán tự Kanji",
        "JLPT N4::Ngữ pháp",
    ]
    for deck_name in completed_decks:
        dk = decks_by_name.get(deck_name)
        if not dk:
            continue
        ordered = await _ordered_cards_for_deck(dk)
        n_mastered = int(round(len(ordered) * 0.80))
        for idx_m, c in enumerate(ordered[:n_mastered]):
            ivl = rng.randint(42, 120)
            c.type = 2
            c.queue = 2
            c.ivl = ivl
            c.due = today_days + rng.randint(15, 75)
            c.reps = rng.randint(5, 10)
            c.lapses = 0
            c.factor = rng.randint(2550, 2800)
            c.fsrs_stability = float(ivl)
            c.fsrs_difficulty = round(rng.uniform(3.2, 4.4), 2)
            # Sample historical review logs (16-28 days ago) for 30-day stats consistency
            if idx_m % 12 == 0:
                d_start = day_start_dt - timedelta(days=rng.randint(16, 28))
                db.add(
                    Revlog(
                        user_id=user.id,
                        card_id=c.id,
                        rating=rng.choice([3, 3, 4, 4]),
                        new_ivl=ivl,
                        last_ivl=max(1, ivl // 2),
                        factor=c.factor,
                        time_taken_ms=rng.randint(1100, 3200),
                        review_type=int(ReviewType.REVIEW),
                        created_at=d_start + timedelta(minutes=rng.randint(360, 900)),
                    )
                )

    # Active study progress: JLPT N3 (Kanji, Vocab, Grammar) + Tiếng Nhật Chuyên ngành::Cơ khí
    # Keep today's remaining review + new load realistic (~47 cards left after ~32 reviews done earlier today).
    # Tuple: (deck_name, mastered, strong_fut, today_new_done, strong_due, weak, learning)
    study_plan = [
        ("JLPT N3::Từ vựng", 165, 36, 10, 3, 2, 1),
        ("JLPT N3::Hán tự Kanji", 145, 31, 10, 3, 2, 1),
        ("JLPT N3::Ngữ pháp", 95, 42, 4, 2, 1, 1),
        ("Tiếng Nhật Chuyên ngành::Cơ khí", 42, 12, 2, 1, 1, 0),
    ]

    reviewed_cards_pool: list[tuple[Card, str]] = []
    today_first_seen_cards: list[Card] = []
    quiz_deck_cards: dict[str, list[Card]] = {}

    for deck_name, n_mastered, n_strong_fut, n_today_new, n_strong_due, n_weak, n_learn in study_plan:
        dk = decks_by_name.get(deck_name)
        if not dk:
            continue

        total_needed = n_mastered + n_strong_fut + n_today_new + n_strong_due + n_weak + n_learn
        ordered_cards = await _ordered_cards_for_deck(dk)
        chosen = ordered_cards[:total_needed]
        quiz_deck_cards[deck_name] = chosen[:15]

        cursor = 0
        for _ in range(min(n_mastered, max(0, len(chosen) - cursor))):
            c = chosen[cursor]
            cursor += 1
            ivl = rng.randint(24, 68)
            c.type = 2
            c.queue = 2
            c.ivl = ivl
            c.due = today_days + rng.randint(4, 24)
            c.reps = rng.randint(5, 9)
            c.lapses = 0
            c.factor = rng.randint(2500, 2750)
            c.fsrs_stability = float(ivl)
            c.fsrs_difficulty = round(rng.uniform(3.6, 4.6), 2)
            reviewed_cards_pool.append((c, "mastered"))

        for _ in range(min(n_strong_fut, max(0, len(chosen) - cursor))):
            c = chosen[cursor]
            cursor += 1
            ivl = rng.randint(9, 19)
            c.type = 2
            c.queue = 2
            c.ivl = ivl
            c.due = today_days + rng.randint(1, 10)
            c.reps = rng.randint(3, 5)
            c.lapses = 0
            c.factor = rng.randint(2400, 2550)
            c.fsrs_stability = float(ivl)
            c.fsrs_difficulty = round(rng.uniform(4.6, 5.4), 2)
            reviewed_cards_pool.append((c, "strong"))

        # Cards newly learned earlier today (count toward new_done_today, scheduled in future)
        for _ in range(min(n_today_new, max(0, len(chosen) - cursor))):
            c = chosen[cursor]
            cursor += 1
            ivl = rng.randint(1, 4)
            c.type = 2
            c.queue = 2
            c.ivl = ivl
            c.due = today_days + ivl
            c.reps = 1
            c.lapses = 0
            c.factor = 2500
            c.fsrs_stability = float(ivl)
            c.fsrs_difficulty = round(rng.uniform(4.4, 5.3), 2)
            today_first_seen_cards.append(c)

        for _ in range(min(n_strong_due, max(0, len(chosen) - cursor))):
            c = chosen[cursor]
            cursor += 1
            ivl = rng.randint(8, 16)
            c.type = 2
            c.queue = 2
            c.ivl = ivl
            c.due = today_days - rng.randint(0, 1)
            c.reps = rng.randint(2, 5)
            c.lapses = 0
            c.factor = rng.randint(2350, 2500)
            c.fsrs_stability = float(ivl)
            c.fsrs_difficulty = round(rng.uniform(4.8, 5.8), 2)
            reviewed_cards_pool.append((c, "strong"))

        for idx_w in range(min(n_weak, max(0, len(chosen) - cursor))):
            c = chosen[cursor]
            cursor += 1
            ivl = rng.randint(1, 5)
            c.type = 2
            c.queue = 2
            c.ivl = ivl
            c.due = today_days
            c.reps = rng.randint(3, 7)
            c.lapses = rng.randint(1, 3)
            c.factor = rng.randint(1750, 2020)
            c.flags = 1 if idx_w % 2 == 0 else 0
            c.fsrs_stability = round(rng.uniform(1.4, 2.8), 2)
            c.fsrs_difficulty = round(rng.uniform(7.2, 8.6), 2)
            reviewed_cards_pool.append((c, "weak"))

        for _ in range(min(n_learn, max(0, len(chosen) - cursor))):
            c = chosen[cursor]
            cursor += 1
            c.type = 1
            c.queue = 1
            c.due = now_ts - rng.randint(60, 1800)
            c.ivl = 0
            c.reps = 1
            c.lapses = 0
            c.left = 1001
            c.factor = 2500
            c.fsrs_stability = 1.2
            c.fsrs_difficulty = 5.5
            reviewed_cards_pool.append((c, "learning"))

        # Extra future-scheduled weak & interday-learning cards on hero KG deck (JLPT N3::Ngữ pháp)
        # so the Knowledge Graph visibly shows all 5 mastery colors without inflating today's due count.
        if deck_name == "JLPT N3::Ngữ pháp":
            extra_slice = ordered_cards[cursor : cursor + 28]
            for c in extra_slice[:16]:
                c.type = 2
                c.queue = 2
                c.ivl = rng.randint(2, 5)
                c.due = today_days + rng.randint(1, 3)
                c.reps = rng.randint(4, 7)
                c.lapses = 3
                c.factor = rng.randint(1750, 1980)
                c.fsrs_stability = 2.0
                c.fsrs_difficulty = 7.9
                reviewed_cards_pool.append((c, "weak"))
            for c in extra_slice[16:28]:
                c.type = 1
                c.queue = 3
                c.due = today_days + 1
                c.ivl = 1
                c.reps = 2
                c.lapses = 0
                c.left = 1001
                c.factor = 2500
                c.fsrs_stability = 1.5
                c.fsrs_difficulty = 5.3
                reviewed_cards_pool.append((c, "learning"))

            # Ensure a medium-sized cluster (30..65 nodes) showcases all 5 mastery colors
            edge_pairs = (
                await db.execute(
                    select(KnowledgeEdge.source_card_id, KnowledgeEdge.target_card_id)
                    .where(KnowledgeEdge.user_id == user.id, KnowledgeEdge.deck_id == dk.id)
                )
            ).all()
            if edge_pairs:
                adj_c: dict[int, list[int]] = {}
                for s_id, t_id in edge_pairs:
                    adj_c.setdefault(s_id, []).append(t_id)
                    adj_c.setdefault(t_id, []).append(s_id)
                visited_c: set[int] = set()
                components: list[list[int]] = []
                for start_id in adj_c:
                    if start_id in visited_c:
                        continue
                    comp: list[int] = []
                    stack = [start_id]
                    visited_c.add(start_id)
                    while stack:
                        cur = stack.pop()
                        comp.append(cur)
                        for nb in adj_c.get(cur, []):
                            if nb not in visited_c:
                                visited_c.add(nb)
                                stack.append(nb)
                    components.append(comp)
                target_comp = next((cp for cp in sorted(components, key=len, reverse=True) if 30 <= len(cp) <= 65), None)
                if target_comp:
                    by_id_map = {c.id: c for c in ordered_cards}
                    comp_new = [by_id_map[cid] for cid in target_comp if cid in by_id_map and by_id_map[cid].queue == 0]
                    for c in comp_new[:3]:
                        c.type, c.queue, c.due, c.ivl, c.reps, c.lapses, c.left, c.factor = (
                            1, 3, today_days + 1, 1, 2, 0, 1001, 2500
                        )
                        c.fsrs_stability, c.fsrs_difficulty = 1.5, 5.2
                    for c in comp_new[3:6]:
                        c.type, c.queue, c.due, c.ivl, c.reps, c.lapses, c.factor = (
                            2, 2, today_days + 2, 3, 4, 3, 1850
                        )
                        c.fsrs_stability, c.fsrs_difficulty = 2.1, 7.8
                    for c in comp_new[6:10]:
                        c.type, c.queue, c.due, c.ivl, c.reps, c.lapses, c.factor = (
                            2, 2, today_days + 6, 12, 4, 0, 2480
                        )
                        c.fsrs_stability, c.fsrs_difficulty = 12.0, 4.9
                    for c in comp_new[10:15]:
                        c.type, c.queue, c.due, c.ivl, c.reps, c.lapses, c.factor = (
                            2, 2, today_days + 18, 35, 6, 0, 2650
                        )
                        c.fsrs_stability, c.fsrs_difficulty = 35.0, 4.0

    # 14-day review history (days_ago 13 down to 1 on prior cards, plus today's 26 new + 6 reviews = 32)
    daily_review_counts = [
        (13, 26), (12, 22), (11, 41), (10, 31), (9, 35), (8, 28), (7, 45),
        (6, 39), (5, 24), (4, 34), (3, 30), (2, 43), (1, 37),
    ]
    elapsed_today = max(timedelta(minutes=20), now_utc - day_start_dt - timedelta(minutes=2))
    pool_len = max(1, len(reviewed_cards_pool))
    pool_idx = 0

    for days_ago, target_count in daily_review_counts:
        for _ in range(target_count):
            c, tier = reviewed_cards_pool[pool_idx % pool_len]
            pool_idx += 1

            d_start = day_start_dt - timedelta(days=days_ago)
            rev_dt = d_start + timedelta(minutes=rng.randint(360, 1020))

            if tier == "weak":
                rating = 1 if rng.random() < 0.55 else rng.choice([2, 3])
            elif tier == "learning":
                rating = 1 if rng.random() < 0.22 else rng.choice([3, 3, 4])
            elif tier == "strong":
                rating = 1 if rng.random() < 0.08 else rng.choice([2, 3, 3, 4])
            else:  # mastered
                rating = 1 if rng.random() < 0.03 else rng.choice([3, 3, 4, 4])

            db.add(
                Revlog(
                    user_id=user.id,
                    card_id=c.id,
                    rating=rating,
                    new_ivl=max(1, c.ivl) if rating > 1 else 0,
                    last_ivl=max(0, c.ivl - 2),
                    factor=c.factor,
                    time_taken_ms=rng.randint(1350, 5800),
                    review_type=int(ReviewType.LEARN if c.type == 1 else ReviewType.REVIEW),
                    created_at=rev_dt,
                )
            )

    # Today's completed activity: 26 new cards learned earlier today + 6 due reviews = 32 / 60 lượt
    today_events: list[tuple[Card, int, int]] = [(c, int(ReviewType.LEARN), 3) for c in today_first_seen_cards]
    for k in range(6):
        c, _ = reviewed_cards_pool[k % pool_len]
        today_events.append((c, int(ReviewType.REVIEW), rng.choice([3, 3, 4])))
    total_today = max(1, len(today_events))
    for j, (c, rtype, rating) in enumerate(today_events):
        frac = 0.08 + 0.88 * ((j + 0.5) / total_today)
        rev_dt = day_start_dt + timedelta(seconds=int(elapsed_today.total_seconds() * frac))
        db.add(
            Revlog(
                user_id=user.id,
                card_id=c.id,
                rating=rating,
                new_ivl=max(1, c.ivl),
                last_ivl=0 if rtype == int(ReviewType.LEARN) else max(0, c.ivl - 2),
                factor=c.factor,
                time_taken_ms=rng.randint(1400, 4800),
                review_type=rtype,
                created_at=rev_dt,
            )
        )

    # DailyDeckProgress for active N3 + Cơ khí decks
    daily_study_decks = [
        ("JLPT N3::Từ vựng", 580_000),
        ("JLPT N3::Hán tự Kanji", 490_000),
        ("JLPT N3::Ngữ pháp", 360_000),
        ("Tiếng Nhật Chuyên ngành::Cơ khí", 290_000),
    ]
    for deck_name, ms in daily_study_decks:
        dk = decks_by_name.get(deck_name)
        if not dk:
            continue
        for d_off, factor in [(0, 1.0), (1, 0.85), (2, 1.15)]:
            db.add(
                DailyDeckProgress(
                    user_id=user.id,
                    deck_id=dk.id,
                    day_num=today_days - d_off,
                    extra_new_quota=0,
                    extra_review_quota=0,
                    study_time_ms=int(ms * factor),
                )
            )

    # 3 Recent Quiz Sessions across active JLPT N3 & Cơ khí decks
    quiz_specs = [
        ("JLPT N3::Từ vựng", "quiz-classic-front_to_back-srs", 10, 9, 1450, 135, 92, timedelta(days=2, hours=3)),
        ("JLPT N3::Ngữ pháp", "quiz-speed_blitz-front_to_back-nosrs", 10, 8, 1280, 110, 68, timedelta(days=1, hours=5)),
        ("JLPT N3::Hán tự Kanji", "quiz-survival-front_to_back-srs", 10, 10, 1720, 165, 84, timedelta(hours=3)),
    ]
    for deck_name, gtype, total_q, correct_n, score, xp_earned, dur_s, age in quiz_specs:
        dk = decks_by_name.get(deck_name)
        q_cards = quiz_deck_cards.get(deck_name, [])
        if not dk or not q_cards:
            continue
        gs = GameSession(
            id=str(uuid.uuid4()),
            user_id=user.id,
            deck_id=dk.id,
            game_type=gtype,
            total_questions=min(total_q, len(q_cards)),
            correct_count=min(correct_n, len(q_cards)),
            score=score,
            xp_earned=xp_earned,
            duration_seconds=dur_s,
            created_at=now_utc - age,
        )
        db.add(gs)
        await db.flush()
        for idx_q, qc in enumerate(q_cards[:total_q]):
            is_ok = idx_q < correct_n
            db.add(
                GameSessionAnswer(
                    session_id=gs.id,
                    card_id=qc.id,
                    user_answer="A" if is_ok else "B",
                    is_correct=is_ok,
                    response_time_ms=rng.randint(1800, 5200),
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


async def seed_all(reset_hocvien1: bool = False) -> None:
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
            xp=1680,
            streak_days=14,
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
        await _reorganize_jp_decks_into_jlpt_and_specialized(db, u1)

        # Ensure Knowledge Networks exist for primary N3/N4/N5/Specialized decks before showcase progress
        kn_targets = (
            "JLPT N3::Ngữ pháp",
            "JLPT N3::Hán tự Kanji",
            "JLPT N3::Từ vựng",
            "JLPT N4::Ngữ pháp",
            "JLPT N4::Hán tự Kanji",
            "JLPT N5::Ngữ pháp",
            "JLPT N5::Từ vựng",
            "JLPT N5::Hán tự Kanji",
            "Tiếng Nhật Chuyên ngành::Cơ khí",
        )
        emb_service = EmbeddingService.instance()
        orig_encode = emb_service.encode_texts
        patched_offline = False
        try:
            for kn_name in kn_targets:
                kn_deck = (
                    await db.execute(
                        select(Deck).where(Deck.user_id == u1.id, Deck.name == kn_name)
                    )
                ).scalars().first()
                if not kn_deck:
                    continue
                has_kn = (
                    await db.execute(
                        select(KnowledgeNetwork.id).where(
                            KnowledgeNetwork.user_id == u1.id,
                            KnowledgeNetwork.deck_id == kn_deck.id,
                        )
                    )
                ).scalars().first()
                if has_kn:
                    continue
                if not patched_offline and not emb_service.is_available():
                    _install_deterministic_kn_embedder()
                    patched_offline = True
                print(f"[hocvien1] Building Knowledge Network for {kn_deck.name}...")
                await KnowledgeNetworkService.start_build_job(db, u1.id, kn_deck.id)
                await KnowledgeNetworkService.build_deck_network(
                    db, u1.id, kn_deck.id, f"seed_kn_{kn_deck.id}"
                )
        finally:
            if patched_offline:
                emb_service.encode_texts = orig_encode  # type: ignore[assignment]

        await seed_hocvien1_showcase_data(db, u1, reset_progress=reset_hocvien1)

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
    parser = argparse.ArgumentParser(description="Seed Memora multi-user mock data.")
    parser.add_argument(
        "--reset-hocvien1",
        action="store_true",
        help="Reset hocvien1 SRS state/revlogs/quiz history while keeping decks & knowledge networks.",
    )
    args = parser.parse_args()
    asyncio.run(seed_all(reset_hocvien1=args.reset_hocvien1))
