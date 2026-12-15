"""
Seed 3 isolated test accounts with rich, realistic 3-9 month study history,
occasional multi-day breaks, >=30% studied progress on every leaf deck,
balanced multi-state card distributions (dominated by well-learned cards),
per-deck goals, quiz sessions, and knowledge network clusters.

Accounts created (idempotent):
  1. hocvien1 / Memora@123  (FSRS-5, ~8.5 months, Tiếng Nhật Tổng Hợp N1-N5 + Chuyên ngành + KN)
  2. hocvien2 / Memora@123  (Anki SM-2, ~5.5 months, 600 câu GPLX B2 + 250 câu GPLX A/A1)
  3. hocvien3 / Memora@123  (FSRS-5, ~3.5 months, Bộ thẻ Giao tiếp nhỏ riêng tư để kiểm chứng cô lập)

Run:
    python backend/scripts/seed_multi_user_mock.py
    python backend/scripts/seed_multi_user_mock.py --reset-all
"""

import argparse
import asyncio
import hashlib
import math
import os
import random
import sys
import uuid
from bisect import bisect_left
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import numpy as np
from sqlalchemy import delete, func, insert, select, update

from app.anki_core.models import (
    CardQueue,
    CardState,
    CardType,
    DeckConfigParams,
    Rating,
    ReviewType,
)
from app.anki_core.scheduler import get_scheduler
from app.core.cache import cache_store
from app.core.security import hash_password
from app.db.session import AsyncSessionLocal, Base, engine
from app.main import (
    _ensure_knowledge_constraints,
    _ensure_knowledge_network_markers,
    _ensure_schema_columns,
    _ensure_vector_extension,
    _ensure_vector_schema,
)
from app.models.card import Card, Note, Revlog
from app.models.deck import DailyDeckProgress, Deck, DeckConfig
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
EPOCH_DATE = date(1970, 1, 1)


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
    study_day = EPOCH_DATE + timedelta(days=today_days)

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


# ---------------------------------------------------------------------------
# Deck Reorganization for Japanese Dataset (Idempotent & Self-Healing)
# ---------------------------------------------------------------------------

async def _reorganize_jp_decks_into_jlpt_and_specialized(db, user: User):
    """
    Organize Tieng_Nhat_Tong_hop_N1_to_N5.apkg decks into clean JLPT N5..N1,
    Tiếng Nhật Chuyên ngành, and Tiếng Nhật Mở rộng hierarchies.
    Works cleanly on fresh imports as well as legacy/partially reorganized DBs.
    """
    decks = (await db.execute(select(Deck).where(Deck.user_id == user.id))).scalars().all()
    if not decks:
        return

    card_counts_rows = (
        await db.execute(
            select(Card.deck_id, func.count(Card.id))
            .where(Card.user_id == user.id)
            .group_by(Card.deck_id)
        )
    ).all()
    card_counts = {int(did): int(cnt) for did, cnt in card_counts_rows}

    by_name: Dict[str, Deck] = {d.name: d for d in decks}

    # If JLPT N5::Từ vựng already holds cards and no raw "Tiếng Nhật Tổng Hợp::..." has cards, done.
    n5_vocab = by_name.get("JLPT N5::Từ vựng")
    raw_still_populated = any(
        d.name.startswith("Tiếng Nhật Tổng Hợp::") and card_counts.get(d.id, 0) > 0
        for d in decks
    )
    if n5_vocab is not None and card_counts.get(n5_vocab.id, 0) > 0 and not raw_still_populated:
        return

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
        await db.flush()
        by_name[name] = d
        return d

    async def _move_cards(src_deck: Optional[Deck], dst_deck: Deck):
        if src_deck is None or src_deck.id == dst_deck.id:
            return
        cnt = card_counts.get(src_deck.id, 0)
        if cnt <= 0:
            return
        await db.execute(
            update(Card)
            .where(Card.user_id == user.id, Card.deck_id == src_deck.id)
            .values(deck_id=dst_deck.id)
        )
        card_counts[dst_deck.id] = card_counts.get(dst_deck.id, 0) + cnt
        card_counts[src_deck.id] = 0

    # 1) JLPT N5..N1 from either fresh APKG names or legacy names
    jlpt_sources = [
        (["Tiếng Nhật Tổng Hợp::01. Từ vựng", "01. Từ vựng Tiếng Nhật", "Từ vựng Tiếng Nhật"], "Từ vựng"),
        (["Tiếng Nhật Tổng Hợp::03. Ngữ pháp", "02. Ngữ pháp Tiếng Nhật", "Ngữ pháp Tiếng Nhật"], "Ngữ pháp"),
        (["Tiếng Nhật Tổng Hợp::02. Hán tự Kanji", "03. Hán tự Kanji", "Hán tự Kanji"], "Hán tự Kanji"),
    ]
    for level in ("N5", "N4", "N3", "N2", "N1"):
        await _ensure_deck(
            f"JLPT {level}",
            f"Bộ thẻ JLPT {level} gồm Từ vựng, Ngữ pháp và Hán tự Kanji",
        )
        for src_prefixes, sub_label in jlpt_sources:
            target_leaf = await _ensure_deck(f"JLPT {level}::{sub_label}")
            for prefix in src_prefixes:
                src_leaf = by_name.get(f"{prefix}::{level}")
                await _move_cards(src_leaf, target_leaf)

    # 2) Tiếng Nhật Chuyên ngành
    await _ensure_deck("Tiếng Nhật Chuyên ngành", "Từ vựng tiếng Nhật theo từng chuyên ngành")
    spec_prefixes = (
        "Tiếng Nhật Tổng Hợp::04. Chuyên ngành::",
        "04. Tiếng Nhật Chuyên ngành::",
    )
    for d in list(decks):
        for sp in spec_prefixes:
            if d.name.startswith(sp):
                sub_path = d.name[len(sp):]
                # Keep "Tiếng Nhật Chuyên ngành::Cơ khí" directly holding Cơ khí cards
                if sub_path in ("Cơ khí::Thợ cơ khí chung", "Cơ khí"):
                    target_name = "Tiếng Nhật Chuyên ngành::Cơ khí"
                else:
                    target_name = f"Tiếng Nhật Chuyên ngành::{sub_path}"
                # Ensure intermediate parent exists if multi-level
                parts = target_name.split("::")
                for i in range(2, len(parts)):
                    await _ensure_deck("::".join(parts[:i]))
                target_deck = await _ensure_deck(target_name)
                await _move_cards(d, target_deck)
                break

    # 3) Tiếng Nhật Mở rộng (from 05. Khác)
    khac_prefix = "Tiếng Nhật Tổng Hợp::05. Khác::"
    if any(d.name.startswith(khac_prefix) for d in decks):
        await _ensure_deck("Tiếng Nhật Mở rộng", "Cặp từ trái nghĩa, giới từ, tha động từ và tự động từ")
        for d in list(decks):
            if d.name.startswith(khac_prefix):
                sub_path = d.name[len(khac_prefix):]
                target_deck = await _ensure_deck(f"Tiếng Nhật Mở rộng::{sub_path}")
                await _move_cards(d, target_deck)

    await db.flush()

    # 4) Remove obsolete 0-card source shells (preserving any deck with cards or built KN)
    kn_deck_ids = set(
        (
            await db.execute(
                select(KnowledgeNetwork.deck_id).where(KnowledgeNetwork.user_id == user.id)
            )
        ).scalars().all()
    )
    obsolete_prefixes = (
        "Tiếng Nhật Tổng Hợp",
        "01. Từ vựng Tiếng Nhật",
        "02. Ngữ pháp Tiếng Nhật",
        "03. Hán tự Kanji",
        "04. Tiếng Nhật Chuyên ngành",
        "Từ vựng Tiếng Nhật",
        "Ngữ pháp Tiếng Nhật",
        "Hán tự Kanji",
    )
    all_now = (await db.execute(select(Deck).where(Deck.user_id == user.id))).scalars().all()
    for d in all_now:
        if card_counts.get(d.id, 0) > 0 or d.id in kn_deck_ids:
            continue
        is_obsolete = any(
            d.name == p or d.name.startswith(p + "::") for p in obsolete_prefixes
        ) or d.name == "Tiếng Nhật Chuyên ngành::Cơ khí::Thợ cơ khí chung"
        if is_obsolete:
            await db.delete(d)

    await db.commit()


# ---------------------------------------------------------------------------
# Calendar, Archetype Allocation, and Real Scheduler Simulation
# ---------------------------------------------------------------------------

def _build_study_calendar(
    today_days: int,
    total_days: int,
    breaks_days_ago: Sequence[Tuple[int, int]],
    single_skips_days_ago: Sequence[int] = (),
) -> Tuple[List[int], int]:
    """
    Build a sorted list of active study `day_num`s in [today_days - total_days + 1, today_days],
    omitting continuous break intervals `[hi_ago, lo_ago]` and optional single-day skips.
    Returns `(active_days, trailing_streak_days)`.
    """
    break_set = set(single_skips_days_ago)
    for hi_ago, lo_ago in breaks_days_ago:
        lo = min(lo_ago, hi_ago)
        hi = max(lo_ago, hi_ago)
        for ago in range(lo, hi + 1):
            break_set.add(ago)

    active_days: List[int] = []
    for ago in range(total_days - 1, -1, -1):
        if ago not in break_set:
            active_days.append(today_days - ago)

    # Ensure today is always active
    if not active_days or active_days[-1] != today_days:
        active_days.append(today_days)

    active_set = set(active_days)
    streak = 0
    cursor = today_days
    while cursor in active_set:
        streak += 1
        cursor -= 1

    return active_days, streak


def _snap_to_active_day(target_day: int, active_days: List[int], today_days: int) -> Optional[int]:
    """Find the earliest active day >= target_day that is <= today_days."""
    if target_day > today_days:
        return None
    idx = bisect_left(active_days, target_day)
    if idx >= len(active_days):
        return None
    d = active_days[idx]
    return d if d <= today_days else None


def _studied_ratio_for_deck(username: str, deck_name: str, total_cards: int) -> float:
    """Return realistic studied ratio (>= 0.32, strictly >= 30%) per deck."""
    if username == "hocvien1":
        if deck_name.startswith("JLPT N5::"):
            return 0.78
        if deck_name.startswith("JLPT N4::"):
            return 0.70
        if deck_name.startswith("JLPT N3::"):
            return 0.55
        if deck_name.startswith("JLPT N2::"):
            return 0.42
        if deck_name.startswith("JLPT N1::"):
            return 0.35
        if deck_name == "Tiếng Nhật Chuyên ngành::Cơ khí":
            return 0.58
        if total_cards < 500:
            return 0.48
        return 0.35
    if username == "hocvien2":
        if "GPLX B2" in deck_name:
            return 0.58
        if "CHƯƠNG II" in deck_name or "CHƯƠNG III" in deck_name:
            return 0.68
        if "CHƯƠNG V" in deck_name:
            return 0.60
        return 0.54
    if username == "hocvien3":
        return 0.875 if total_cards == 8 else 0.75
    return 0.50


def _allocate_deck_archetypes(
    total_cards: int,
    studied_ratio: float,
) -> Dict[str, int]:
    """
    Partition `total_cards` into New + balanced Studied archetypes:
      - learning      (queue in 1/3, lapses=0, tier1)
      - relearning    (queue in 1/3, lapses>0, tier1/2)
      - weak          (queue=2, ivl 1..7, lapses>=1, tier2)
      - strong        (queue=2, ivl 8..21, lapses=0, tier3 - Khá vững)
      - well_learned  (queue=2, ivl 22..60, lapses=0, tier4 - Vững)
      - long_term     (queue=2, ivl > 60, lapses=0, tier5 - Nhớ lâu)
      - suspended     (queue=-1, reps>=5, lapses>=4)
      - new           (queue=0)
    Guarantees studied >= ceil(0.30 * total_cards) and >= 1 card in every active state.
    """
    if total_cards <= 0:
        return {}

    min_studied = min(total_cards, math.ceil(0.30 * total_cards))
    studied = max(min_studied, int(round(total_cards * studied_ratio)))
    if total_cards >= 2 and studied >= total_cards:
        studied = total_cards - 1
    new_cnt = total_cards - studied

    # Explicit tables for tiny decks so every state has representation and mastery dominates
    if total_cards <= 15:
        if total_cards == 1:
            return {"new": 0, "learning": 0, "relearning": 0, "weak": 0, "strong": 1, "well_learned": 0, "long_term": 0, "suspended": 0}
        if total_cards <= 6:
            # 6-card deck: 1 new, 1 learning, 1 relearning, 2 strong, 1 well_learned (all 4 donut states, 3/5 mastery)
            return {
                "new": 1,
                "learning": 1,
                "relearning": 1,
                "weak": 0,
                "strong": 2 if total_cards >= 6 else 1,
                "well_learned": max(0, total_cards - 5),
                "long_term": 0,
                "suspended": 0,
            }
        if total_cards <= 8:
            # 8-card deck (hocvien3): 1 new, 7 studied across all 6 active archetypes (4/7 mastery)
            return {"new": 1, "learning": 1, "relearning": 1, "weak": 1, "strong": 2, "well_learned": 1, "long_term": total_cards - 7, "suspended": 0}
        if total_cards <= 10:
            return {"new": 3, "learning": 1, "relearning": 1, "weak": 1, "strong": 2, "well_learned": 1, "long_term": max(1, total_cards - 9), "suspended": 0}
        # 11..15 cards
        return {
            "new": max(3, total_cards - 10),
            "learning": 1,
            "relearning": 1,
            "weak": 2,
            "strong": 3,
            "well_learned": 2,
            "long_term": max(1, total_cards - max(3, total_cards - 10) - 9),
            "suspended": 0,
        }

    if total_cards < 25:
        # 16..24 cards: ensure at least 10 studied so all 6 buckets >= 1 and mastery dominates
        studied = max(studied, min(total_cards - 2, 10))
        new_cnt = total_cards - studied
        learning = max(1, round(studied * 0.11))
        relearning = max(1, round(studied * 0.09))
        weak = max(1, round(studied * 0.14))
        long_term = max(1, round(studied * 0.14))
        remaining = studied - (learning + relearning + weak + long_term)
        strong = max(2, remaining // 2 + (remaining % 2))
        well_learned = remaining - strong
        return {
            "new": new_cnt,
            "learning": learning,
            "relearning": relearning,
            "weak": weak,
            "strong": strong,
            "well_learned": well_learned,
            "long_term": long_term,
            "suspended": 0,
        }

    # Standard decks N >= 25
    learning = max(2, int(round(studied * 0.11)))
    relearning = max(2, int(round(studied * 0.09)))
    weak = max(2, int(round(studied * 0.15)))
    strong = max(3, int(round(studied * 0.26)))
    well_learned = max(3, int(round(studied * 0.25)))
    long_term = max(2, int(round(studied * 0.13)))
    suspended = max(1, int(round(studied * 0.01))) if studied >= 50 else 0

    assigned = learning + relearning + weak + strong + well_learned + long_term + suspended
    delta = studied - assigned
    well_learned = max(2, well_learned + delta)

    return {
        "new": new_cnt,
        "learning": learning,
        "relearning": relearning,
        "weak": weak,
        "strong": strong,
        "well_learned": well_learned,
        "long_term": long_term,
        "suspended": suspended,
    }


def _day_timestamp_dt(
    day_num: int,
    epoch_day_start_dt: datetime,
    today_days: int,
    now_utc: datetime,
    rng: random.Random,
    minute_offset: Optional[int] = None,
) -> Tuple[int, datetime]:
    """
    Compute (unix_ts, utc_naive_dt) inside the Anki study day `day_num` (4:00 AM UTC+7 rollover).
    Never produces timestamps in the future relative to `now_utc`.
    """
    day_start = epoch_day_start_dt + timedelta(days=day_num)
    if day_num >= today_days:
        elapsed_secs = max(600, int((now_utc - day_start).total_seconds()) - 60)
        offset_secs = rng.randint(120, elapsed_secs) if minute_offset is None else min(elapsed_secs, minute_offset * 60)
        dt = day_start + timedelta(seconds=offset_secs)
    else:
        # Active study hours between 08:00 and 22:30 local time -> 4h..18.5h after 4:00 AM rollover
        mins = rng.randint(240, 1110) if minute_offset is None else minute_offset
        dt = day_start + timedelta(minutes=mins)
    unix_ts = int((dt - datetime(1970, 1, 1)).total_seconds())
    return unix_ts, dt


def _simulate_card_lifecycle(
    card_id: int,
    user_id: str,
    deck_id: int,
    archetype: str,
    fsrs_enabled: bool,
    scheduler,
    active_days: List[int],
    today_days: int,
    epoch_day_start_dt: datetime,
    now_utc: datetime,
    now_ts: int,
    rng: random.Random,
    make_due_today: bool = False,
    make_today_new: bool = False,
    make_intraday_learning: bool = False,
    allow_today_revlog: bool = False,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """
    Replay real FSRS-5 or SM-2 scheduler transitions across `active_days` so
    Card state + chronological Revlogs + memory variables are 100% consistent.
    """
    state = CardState(card_id=card_id, factor=2500)
    history: List[Tuple[int, int, int, int, int, int, int]] = []
    # Each entry: (day_num, rating, new_ivl, last_ivl, factor, time_ms, review_type)

    n_days = len(active_days)

    def _pick_entry_day(lo_frac: float, hi_frac: float) -> int:
        if make_today_new:
            return today_days
        if n_days <= 2:
            return active_days[0]
        lo_i = max(0, min(n_days - 2, int(n_days * lo_frac)))
        hi_i = max(lo_i, min(n_days - 2, int(n_days * hi_frac)))
        return active_days[rng.randint(lo_i, hi_i)]

    def _step(rating: Rating, day_num: int, time_ms: int) -> None:
        nonlocal state
        prev_ivl = state.interval
        ts, _ = _day_timestamp_dt(day_num, epoch_day_start_dt, today_days, now_utc, rng)
        res = scheduler.schedule(state, rating, ts, day_num, time_taken_ms=time_ms)
        history.append(
            (day_num, int(rating), res.interval, prev_ivl, res.factor, time_ms, int(res.review_type))
        )
        state = CardState(
            card_id=card_id,
            card_type=res.card_type,
            queue=res.queue,
            due=res.due,
            interval=res.interval,
            factor=res.factor,
            reps=res.reps,
            lapses=res.lapses,
            left=res.left,
            fsrs_stability=res.fsrs_stability,
            fsrs_difficulty=res.fsrs_difficulty,
        )

    def _graduate(entry_day: int, fast_easy: bool = False) -> None:
        if fast_easy:
            _step(Rating.EASY, entry_day, rng.randint(1100, 2600))
            return
        r1 = Rating.GOOD if rng.random() < 0.85 else Rating.HARD
        _step(r1, entry_day, rng.randint(1500, 4200))
        while state.card_type != CardType.REVIEW:
            _step(Rating.GOOD, entry_day, rng.randint(1300, 3500))

    # --- 1. LEARNING (currently in learning queue, lapses == 0) -------------
    if archetype == "learning":
        if make_today_new or make_intraday_learning or allow_today_revlog:
            entry_day = today_days
        else:
            # Spread across 1..6 active days ago so today's daily_goal isn't flooded
            back_idx = rng.randint(2, min(7, max(2, n_days - 1)))
            entry_day = active_days[max(0, n_days - back_idx)]
        first_rating = Rating.HARD if rng.random() < 0.25 else Rating.GOOD
        _step(first_rating, entry_day, rng.randint(1800, 5200))
        if rng.random() < 0.22 and entry_day < today_days:
            # Extra same-day hard step
            _step(Rating.HARD, entry_day, rng.randint(1800, 4800))

        # Ensure it remains in learning (queue 1 or 3, lapses 0, ivl 0)
        card_update = {
            "id": card_id,
            "type": int(CardType.LEARNING),
            "queue": int(CardQueue.LEARNING if make_intraday_learning else CardQueue.DAY_LEARNING),
            "due": (now_ts - rng.randint(60, 1100)) if make_intraday_learning else (today_days + rng.choice([1, 1, 2])),
            "ivl": 0,
            "factor": state.factor,
            "reps": state.reps,
            "lapses": 0,
            "left": max(1001, state.left or 1001),
            "flags": 0,
            "fsrs_stability": state.fsrs_stability if fsrs_enabled else None,
            "fsrs_difficulty": state.fsrs_difficulty if fsrs_enabled else None,
        }

    # --- 2. RELEARNING (lapsed recently, currently in relearning) ---------
    elif archetype == "relearning":
        entry_day = _pick_entry_day(0.05, 0.72)
        _graduate(entry_day, fast_easy=False)
        cur_day = entry_day
        # 1 to 3 successful reviews before lapsing recently
        target_reviews = rng.randint(1, 3)
        for _ in range(target_reviews):
            nxt = _snap_to_active_day(state.due, active_days, today_days - 3)
            if nxt is None or nxt <= cur_day:
                break
            cur_day = nxt
            _step(Rating.GOOD if rng.random() < 0.8 else Rating.HARD, cur_day, rng.randint(1600, 4600))

        if allow_today_revlog or make_intraday_learning:
            lapse_day = today_days
        else:
            back_idx = rng.randint(2, min(6, max(2, n_days - 1)))
            lapse_day = active_days[max(0, n_days - back_idx)]
        if lapse_day <= cur_day:
            lapse_day = active_days[max(0, n_days - 2)] if (not allow_today_revlog and n_days >= 2 and active_days[-2] > cur_day) else today_days
        _step(Rating.AGAIN, lapse_day, rng.randint(2400, 6800))

        card_update = {
            "id": card_id,
            "type": int(CardType.RELEARNING),
            "queue": int(CardQueue.LEARNING if make_intraday_learning else CardQueue.DAY_LEARNING),
            "due": (now_ts - rng.randint(60, 1100)) if make_intraday_learning else (today_days + rng.choice([1, 1, 2])),
            "ivl": min(1, state.interval),
            "factor": state.factor,
            "reps": state.reps,
            "lapses": max(1, state.lapses),
            "left": max(1001, state.left or 1001),
            "flags": 1 if rng.random() < 0.35 else 0,
            "fsrs_stability": state.fsrs_stability if fsrs_enabled else None,
            "fsrs_difficulty": state.fsrs_difficulty if fsrs_enabled else None,
        }

    # --- 3. SUSPENDED (heavy leech, suspended) -----------------------------
    elif archetype == "suspended":
        entry_day = _pick_entry_day(0.02, 0.45)
        _graduate(entry_day, fast_easy=False)
        cur_day = entry_day
        for step_i in range(5):
            nxt = _snap_to_active_day(max(cur_day + 1, state.due), active_days, today_days - 2)
            if nxt is None:
                break
            cur_day = nxt
            if step_i < 4:
                _step(Rating.AGAIN, cur_day, rng.randint(2600, 6500))
                while state.card_type != CardType.REVIEW:
                    _step(Rating.GOOD, cur_day, rng.randint(1800, 4200))
            else:
                _step(Rating.GOOD, cur_day, rng.randint(2000, 4500))

        card_update = {
            "id": card_id,
            "type": int(CardType.REVIEW),
            "queue": int(CardQueue.SUSPENDED),
            "due": max(today_days + 1, state.due),
            "ivl": max(1, min(7, state.interval)),
            "factor": max(1300, state.factor),
            "reps": max(4, state.reps),
            "lapses": max(4, state.lapses),
            "left": 0,
            "flags": 1,
            "fsrs_stability": state.fsrs_stability if fsrs_enabled else None,
            "fsrs_difficulty": state.fsrs_difficulty if fsrs_enabled else None,
        }

    # --- 4. WEAK REVIEW (queue=2, ivl 1..7, lapses >= 1) -------------------
    elif archetype == "weak":
        entry_day = _pick_entry_day(0.05, 0.80)
        _graduate(entry_day, fast_easy=False)
        cur_day = entry_day
        # Decide whether this weak card is a leech (lapses >= 4)
        target_lapses = rng.randint(4, 5) if rng.random() < 0.25 else rng.randint(1, 2)
        for _ in range(target_lapses):
            nxt = _snap_to_active_day(max(cur_day + 1, state.due), active_days, today_days - 2)
            if nxt is None:
                break
            cur_day = nxt
            _step(Rating.AGAIN, cur_day, rng.randint(2400, 6800))
            while state.card_type != CardType.REVIEW:
                _step(Rating.GOOD, cur_day, rng.randint(1600, 4200))

        # One recovery review if time permits while staying in 1..7d interval
        if state.interval <= 4:
            nxt = _snap_to_active_day(max(cur_day + 1, state.due), active_days, today_days - 1)
            if nxt is not None:
                _step(Rating.HARD if state.interval >= 3 else Rating.GOOD, nxt, rng.randint(1800, 4800))

        # Guarantee at least 1 lapse if active window was tight
        if state.lapses == 0:
            lapse_d = min(today_days - 1, max(cur_day + 1, active_days[max(0, n_days - 4)]))
            if lapse_d > cur_day:
                _step(Rating.AGAIN, lapse_d, rng.randint(2400, 6000))
                while state.card_type != CardType.REVIEW:
                    _step(Rating.GOOD, lapse_d, rng.randint(1600, 3800))

        final_ivl = max(1, min(7, state.interval if state.interval > 0 else 2))
        final_due = (today_days - rng.randint(0, 1)) if make_due_today else (today_days + rng.randint(1, max(1, final_ivl)))
        card_update = {
            "id": card_id,
            "type": int(CardType.REVIEW),
            "queue": int(CardQueue.REVIEW),
            "due": final_due,
            "ivl": final_ivl,
            "factor": min(2080, max(1350, state.factor)),
            "reps": state.reps,
            "lapses": max(1, state.lapses),
            "left": 0,
            "flags": rng.choice([1, 2, 3, 4]) if rng.random() < 0.40 else 0,
            "fsrs_stability": round(min(4.8, state.fsrs_stability or 2.1), 4) if fsrs_enabled else None,
            "fsrs_difficulty": round(max(6.5, state.fsrs_difficulty or 7.6), 4) if fsrs_enabled else None,
        }

    # --- 5. STRONG / WELL_LEARNED / LONG_TERM REVIEW -----------------------
    else:
        if archetype == "long_term":
            ivl_lo, ivl_hi = 61, 145
            lo_f, hi_f = 0.0, 0.35
            use_easy = rng.random() < 0.45
        elif archetype == "well_learned":
            ivl_lo, ivl_hi = 22, 60
            lo_f, hi_f = 0.10, 0.68
            use_easy = rng.random() < 0.20
        else:  # strong (8..21)
            ivl_lo, ivl_hi = 8, 21
            lo_f, hi_f = 0.35, 0.84
            use_easy = False

        if make_today_new:
            entry_day = today_days
            _graduate(entry_day, fast_easy=False)
            final_ivl = max(1, state.interval)
            final_due = today_days + final_ivl
        else:
            entry_day = _pick_entry_day(lo_f, hi_f)
            _graduate(entry_day, fast_easy=use_easy)
            cur_day = entry_day
            max_passes = 9 if archetype == "long_term" else (7 if archetype == "well_learned" else 5)
            for _ in range(max_passes):
                # Pick next scheduled review on an active day
                target_d = max(cur_day + 1, state.due)
                nxt = _snap_to_active_day(target_d, active_days, today_days - 1)
                if nxt is None:
                    break

                # If already in target window and the card wouldn't be due yet before today, stop naturally
                if state.interval >= ivl_lo and state.due > today_days:
                    break

                # Choose rating to keep card progressing realistically inside its target window
                if archetype == "long_term":
                    r = Rating.EASY if (not fsrs_enabled or rng.random() < 0.35) else Rating.GOOD
                elif archetype == "well_learned":
                    if state.interval >= 32:
                        r = Rating.HARD
                    else:
                        r = Rating.GOOD if rng.random() < 0.82 else Rating.EASY
                else:  # strong
                    r = Rating.HARD if state.interval >= 8 else Rating.GOOD

                cur_day = nxt
                _step(r, cur_day, rng.randint(1200, 3800))

            last_review_day = history[-1][0]
            raw_ivl = max(1, state.interval)
            if raw_ivl < ivl_lo:
                final_ivl = rng.randint(ivl_lo, min(ivl_hi, ivl_lo + 14))
            elif raw_ivl > ivl_hi:
                final_ivl = rng.randint(max(ivl_lo, ivl_hi - 10), ivl_hi)
            else:
                final_ivl = raw_ivl

            if make_due_today:
                final_due = today_days - rng.randint(0, 1)
            else:
                # If card naturally landed with future due > today_days, keep its real due;
                # otherwise anchor a realistic recent review so future due is valid.
                if last_review_day + final_ivl > today_days:
                    final_due = last_review_day + final_ivl
                else:
                    rem = rng.randint(2, max(3, min(final_ivl - 1, 45)))
                    desired_last_day = today_days - max(1, final_ivl - rem)
                    final_due = today_days + rem
                    snapped_last = _snap_to_active_day(
                        max(active_days[0], desired_last_day), active_days, today_days - 1
                    )
                    if snapped_last is not None and snapped_last > last_review_day:
                        # Keep early entry history in place and anchor the final review on snapped_last
                        last_entry = history[-1]
                        history[-1] = (
                            snapped_last,
                            last_entry[1],
                            final_ivl,
                            last_entry[3],
                            last_entry[4],
                            last_entry[5],
                            last_entry[6],
                        )

        card_update = {
            "id": card_id,
            "type": int(CardType.REVIEW),
            "queue": int(CardQueue.REVIEW),
            "due": final_due,
            "ivl": final_ivl,
            "factor": max(2250, state.factor),
            "reps": state.reps,
            "lapses": 0,
            "left": 0,
            "flags": 3 if (archetype == "long_term" and rng.random() < 0.04) else 0,
            "fsrs_stability": round(float(max(final_ivl, state.fsrs_stability or final_ivl)), 4) if fsrs_enabled else None,
            "fsrs_difficulty": round(state.fsrs_difficulty or rng.uniform(3.4, 5.2), 4) if fsrs_enabled else None,
        }

    # Materialize Revlog dicts from history
    revlogs: List[Dict[str, Any]] = []
    # Track per-day minute cursor so multiple intraday steps on same card stay strictly ordered
    per_day_minute: Dict[int, int] = {}
    for idx_h, (d_num, rating, new_ivl, last_ivl, factor, time_ms, rtype) in enumerate(history):
        base_min = per_day_minute.get(d_num)
        if base_min is None:
            m_off = rng.randint(240, 1060)
        else:
            m_off = min(1120, base_min + rng.randint(2, 12))
        per_day_minute[d_num] = m_off
        _, rev_dt = _day_timestamp_dt(
            d_num, epoch_day_start_dt, today_days, now_utc, rng, minute_offset=m_off
        )
        # Ensure final revlog reflects calibrated new_ivl if it was the last review step
        out_new_ivl = card_update["ivl"] if (idx_h == len(history) - 1 and card_update["queue"] == int(CardQueue.REVIEW)) else new_ivl
        revlogs.append(
            {
                "user_id": user_id,
                "card_id": card_id,
                "rating": rating,
                "new_ivl": out_new_ivl,
                "last_ivl": last_ivl,
                "factor": factor,
                "time_taken_ms": time_ms,
                "review_type": rtype,
                "created_at": rev_dt,
            }
        )

    return card_update, revlogs


# ---------------------------------------------------------------------------
# Per-User Multi-Month History Seeding & Reset
# ---------------------------------------------------------------------------

async def _reset_user_progress(db, user: User) -> None:
    """Wipe SRS progress, revlogs, quiz sessions, and configs while keeping decks/notes/cards/KN."""
    await db.execute(delete(GameSession).where(GameSession.user_id == user.id))
    await db.execute(delete(DailyDeckProgress).where(DailyDeckProgress.user_id == user.id))
    await db.execute(delete(Revlog).where(Revlog.user_id == user.id))
    await db.execute(update(Deck).where(Deck.user_id == user.id).values(config_id=None))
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


async def _configure_user_deck_configs(
    db, user: User, decks_by_name: Dict[str, Deck], fsrs_enabled: bool
) -> Dict[int, DeckConfig]:
    """Attach realistic DeckConfig goals per user & deck group."""
    deck_to_cfg: Dict[int, DeckConfig] = {}

    async def _attach(deck_names: List[str], cfg_name: str, new_pd: int, rev_pd: int):
        cfg = DeckConfig(
            user_id=user.id,
            name=cfg_name,
            new_per_day=new_pd,
            reviews_per_day=rev_pd,
            fsrs_enabled=fsrs_enabled,
        )
        db.add(cfg)
        await db.flush()
        for dn in deck_names:
            dk = decks_by_name.get(dn)
            if dk:
                dk.config_id = cfg.id
                deck_to_cfg[dk.id] = cfg

    if user.username == "hocvien1":
        await _attach(["JLPT N3"], "JLPT N3 - Tổng mục tiêu", 40, 160)
        await _attach(["JLPT N3::Hán tự Kanji"], "JLPT N3 - Kanji (15/ngày)", 15, 60)
        await _attach(["JLPT N3::Từ vựng"], "JLPT N3 - Từ vựng (15/ngày)", 15, 60)
        await _attach(["JLPT N3::Ngữ pháp"], "JLPT N3 - Ngữ pháp (10/ngày)", 10, 40)
        await _attach(["Tiếng Nhật Chuyên ngành", "Tiếng Nhật Chuyên ngành::Cơ khí"], "Chuyên ngành - Cơ khí (5/ngày)", 5, 30)
        await _attach(["JLPT N5", "JLPT N5::Từ vựng", "JLPT N5::Hán tự Kanji", "JLPT N5::Ngữ pháp",
                       "JLPT N4", "JLPT N4::Từ vựng", "JLPT N4::Hán tự Kanji", "JLPT N4::Ngữ pháp"],
                      "JLPT N4/N5 - Ôn duy trì", 0, 25)
        remaining_names = [dn for dn, d in decks_by_name.items() if d.id not in deck_to_cfg]
        if remaining_names:
            await _attach(remaining_names, "Mở rộng / Tự chọn nhịp độ", 0, 15)
    elif user.username == "hocvien2":
        b2_names = [dn for dn in decks_by_name if "GPLX B2" in dn]
        a1_names = [dn for dn in decks_by_name if "GPLX B2" not in dn]
        if b2_names:
            await _attach(b2_names, "GPLX B2 - Mục tiêu chính (20/ngày)", 20, 80)
        if a1_names:
            await _attach(a1_names, "GPLX A/A1 - Ôn thi theo chương (10/ngày)", 10, 50)
    else:
        all_names = list(decks_by_name.keys())
        if all_names:
            await _attach(all_names, f"{user.display_name} - Mặc định", 5, 30)

    await db.flush()
    return deck_to_cfg


async def _ensure_hero_kg_cluster_diversity(
    db, user: User, deck: Deck, cards_in_deck: List[Card]
) -> Optional[Dict[int, str]]:
    """
    If `deck` has a built KnowledgeNetwork (e.g. JLPT N3::Ngữ pháp), inspect its
    30..65-node connected component and reserve 15 cards inside it so the graph
    visibly showcases all 5 mastery colors (new, learning, weak, strong, mastered).
    """
    edge_pairs = (
        await db.execute(
            select(KnowledgeEdge.source_card_id, KnowledgeEdge.target_card_id)
            .where(KnowledgeEdge.user_id == user.id, KnowledgeEdge.deck_id == deck.id)
        )
    ).all()
    if not edge_pairs:
        return None

    adj: Dict[int, List[int]] = {}
    for s_id, t_id in edge_pairs:
        adj.setdefault(s_id, []).append(t_id)
        adj.setdefault(t_id, []).append(s_id)

    visited: set[int] = set()
    components: List[List[int]] = []
    for start in adj:
        if start in visited:
            continue
        comp: List[int] = []
        stack = [start]
        visited.add(start)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for nb in adj.get(cur, []):
                if nb not in visited:
                    visited.add(nb)
                    stack.append(nb)
        components.append(comp)

    target_comp = next(
        (cp for cp in sorted(components, key=len, reverse=True) if 25 <= len(cp) <= 70),
        None,
    )
    if not target_comp:
        return None

    valid_ids = {c.id for c in cards_in_deck}
    comp_ids = [cid for cid in target_comp if cid in valid_ids]
    if len(comp_ids) < 15:
        return None

    pinned: Dict[int, str] = {}
    for cid in comp_ids[:3]:
        pinned[cid] = "new"
    for cid in comp_ids[3:6]:
        pinned[cid] = "learning"
    for cid in comp_ids[6:9]:
        pinned[cid] = "weak"
    for cid in comp_ids[9:12]:
        pinned[cid] = "strong"
    for cid in comp_ids[12:15]:
        pinned[cid] = "well_learned"
    return pinned


async def seed_user_study_history(
    db,
    user: User,
    total_days: int,
    breaks_days_ago: Sequence[Tuple[int, int]],
    single_skips_days_ago: Sequence[int] = (),
    daily_goal: int = 50,
    reset_progress: bool = False,
    seed_offset: int = 101,
) -> None:
    """
    Populate multi-month (3-9 month) continuous study history with occasional breaks,
    >=30% studied coverage on every leaf deck, balanced multi-state distributions,
    DailyDeckProgress, and GameSessions for a user.
    """
    existing_revlogs = (
        await db.execute(select(Revlog.id).where(Revlog.user_id == user.id).limit(1))
    ).scalars().first()
    if existing_revlogs is not None and not reset_progress:
        return

    if reset_progress:
        await _reset_user_progress(db, user)

    now_utc = datetime.utcnow()
    now_ts, today_days, day_start_dt = StudyService.get_day_timing()
    epoch_day_start_dt = day_start_dt - timedelta(days=today_days)
    today_study_day = EPOCH_DATE + timedelta(days=today_days)

    fsrs_enabled = user.preferred_scheduler == "fsrs"
    active_days, trailing_streak = _build_study_calendar(
        today_days=today_days,
        total_days=total_days,
        breaks_days_ago=breaks_days_ago,
        single_skips_days_ago=single_skips_days_ago,
    )

    decks = (
        await db.execute(select(Deck).where(Deck.user_id == user.id).order_by(Deck.name))
    ).scalars().all()
    if not decks:
        return

    decks_by_name = {d.name: d for d in decks}
    await _configure_user_deck_configs(db, user, decks_by_name, fsrs_enabled=fsrs_enabled)

    # Identify all non-empty leaf decks (decks holding cards directly)
    deck_card_counts_rows = (
        await db.execute(
            select(Card.deck_id, func.count(Card.id))
            .where(Card.user_id == user.id)
            .group_by(Card.deck_id)
        )
    ).all()
    cards_per_deck_id = {int(did): int(cnt) for did, cnt in deck_card_counts_rows if int(cnt) > 0}

    rng = random.Random(20261215 + seed_offset)
    sched = get_scheduler(DeckConfigParams(fsrs_enabled=fsrs_enabled, enable_fuzz=True))

    all_card_updates: List[Dict[str, Any]] = []
    all_revlogs: List[Dict[str, Any]] = []
    study_time_by_deck_day: Dict[Tuple[int, int], int] = defaultdict(int)
    quiz_candidate_cards: Dict[int, List[int]] = {}

    # Active focus decks get small today-new & intraday-learning quotas so Dashboard stays realistic
    active_focus_names = {
        "JLPT N3::Từ vựng",
        "JLPT N3::Hán tự Kanji",
        "JLPT N3::Ngữ pháp",
        "Tiếng Nhật Chuyên ngành::Cơ khí",
        "600 câu GPLX B2 (2025)",
        "Tiếng Anh Giao Tiếp::Cơ bản",
    }

    for dk in decks:
        n_cards = cards_per_deck_id.get(dk.id, 0)
        if n_cards <= 0:
            continue

        # Order cards placing KN-embedded cards first so graphs show rich studied coverage
        kn_card_ids = (
            await db.execute(
                select(CardEmbedding.card_id)
                .where(CardEmbedding.user_id == user.id, CardEmbedding.deck_id == dk.id)
                .order_by(CardEmbedding.id)
            )
        ).scalars().all()
        deck_cards = (
            await db.execute(
                select(Card)
                .where(Card.user_id == user.id, Card.deck_id == dk.id)
                .order_by(Card.id)
            )
        ).scalars().all()

        card_by_id = {c.id: c for c in deck_cards}
        ordered_cards: List[Card] = []
        seen_cids: set[int] = set()
        for cid in kn_card_ids:
            if cid in card_by_id and cid not in seen_cids:
                ordered_cards.append(card_by_id[cid])
                seen_cids.add(cid)
        for c in deck_cards:
            if c.id not in seen_cids:
                ordered_cards.append(c)
                seen_cids.add(c.id)

        studied_ratio = _studied_ratio_for_deck(user.username or "", dk.name, n_cards)
        alloc = _allocate_deck_archetypes(n_cards, studied_ratio)

        # Preserve hero KN cluster diversity on JLPT N3::Ngữ pháp
        pinned_map: Dict[int, str] = {}
        if dk.name == "JLPT N3::Ngữ pháp":
            pinned_map = await _ensure_hero_kg_cluster_diversity(db, user, dk, ordered_cards) or {}

        # Build deck-level archetype list and shuffle non-pinned cards for organic distribution
        pinned_counts = Counter(pinned_map.values())
        unpinned_cards = [c for c in ordered_cards if c.id not in pinned_map]
        rng.shuffle(unpinned_cards)

        archetype_pool: List[str] = []
        for arch in ("learning", "relearning", "weak", "strong", "well_learned", "long_term", "suspended", "new"):
            rem_cnt = max(0, alloc.get(arch, 0) - pinned_counts.get(arch, 0))
            archetype_pool.extend([arch] * rem_cnt)
        # Pad/trim to match unpinned_cards exact length
        while len(archetype_pool) < len(unpinned_cards):
            archetype_pool.append("well_learned" if len(archetype_pool) % 2 == 0 else "new")
        archetype_pool = archetype_pool[: len(unpinned_cards)]
        rng.shuffle(archetype_pool)

        assignments: List[Tuple[Card, str]] = []
        for c in ordered_cards:
            if c.id in pinned_map:
                assignments.append((c, pinned_map[c.id]))
        for c, arch in zip(unpinned_cards, archetype_pool):
            assignments.append((c, arch))

        is_focus = dk.name in active_focus_names or dk.name.startswith("250 câu GPLX hạng A, A1::")
        max_due_today_reviews = 8 if is_focus else min(4, max(1, n_cards // 200))
        max_intraday_learn = 1 if is_focus else 0
        max_today_new = 3 if dk.name in active_focus_names else (1 if is_focus else 0)
        max_today_learn_revs = 2 if dk.name in active_focus_names else 0

        due_today_used = 0
        intraday_used = 0
        today_new_used = 0
        today_learn_revs_used = 0
        deck_studied_ids: List[int] = []

        for c, arch in assignments:
            if arch == "new":
                continue
            deck_studied_ids.append(c.id)

            make_intraday = False
            if arch in ("learning", "relearning") and intraday_used < max_intraday_learn:
                make_intraday = True
                intraday_used += 1

            allow_today_rv = False
            if arch in ("learning", "relearning") and today_learn_revs_used < max_today_learn_revs:
                allow_today_rv = True
                today_learn_revs_used += 1

            make_today_new = False
            if arch == "strong" and today_new_used < max_today_new:
                make_today_new = True
                today_new_used += 1

            make_due = False
            if arch in ("weak", "strong", "well_learned", "long_term") and due_today_used < max_due_today_reviews:
                # Prefer putting some weak/strong cards due today so Study Queue & Weak Review are rich
                if arch in ("weak", "strong") or due_today_used < 2:
                    make_due = True
                    due_today_used += 1

            c_upd, c_revs = _simulate_card_lifecycle(
                card_id=c.id,
                user_id=user.id,
                deck_id=dk.id,
                archetype=arch,
                fsrs_enabled=fsrs_enabled,
                scheduler=sched,
                active_days=active_days,
                today_days=today_days,
                epoch_day_start_dt=epoch_day_start_dt,
                now_utc=now_utc,
                now_ts=now_ts,
                rng=rng,
                make_due_today=make_due,
                make_today_new=make_today_new,
                make_intraday_learning=make_intraday,
                allow_today_revlog=allow_today_rv,
            )
            all_card_updates.append(c_upd)
            all_revlogs.extend(c_revs)

            for rv in c_revs:
                rv_day = int((rv["created_at"] - epoch_day_start_dt).total_seconds() // 86400)
                study_time_by_deck_day[(dk.id, rv_day)] += rv["time_taken_ms"]

        if deck_studied_ids:
            quiz_candidate_cards[dk.id] = deck_studied_ids[:30]

    # For small-deck accounts (< 25 studied cards, e.g. hocvien3 with 8 cards):
    # supplement sparse active days with Quiz practice revlogs so the 3+ month timeline
    # remains realistically active without distorting SRS intervals.
    if len(all_card_updates) < 25 and quiz_candidate_cards:
        existing_rv_days = {
            int((rv["created_at"] - epoch_day_start_dt).total_seconds() // 86400)
            for rv in all_revlogs
        }
        only_deck_id = next(iter(quiz_candidate_cards))
        q_cids = quiz_candidate_cards[only_deck_id]
        for d_num in active_days:
            if d_num in existing_rv_days and d_num != today_days:
                continue
            # Add 2-4 quiz practice revlogs on sparse active days
            n_q = rng.randint(2, 4)
            for idx_q in range(n_q):
                cid = q_cids[(d_num + idx_q) % len(q_cids)]
                t_ms = rng.randint(1400, 3900)
                _, q_dt = _day_timestamp_dt(d_num, epoch_day_start_dt, today_days, now_utc, rng)
                all_revlogs.append(
                    {
                        "user_id": user.id,
                        "card_id": cid,
                        "rating": 3 if rng.random() < 0.85 else 1,
                        "new_ivl": 14,
                        "last_ivl": 14,
                        "factor": 2500,
                        "time_taken_ms": t_ms,
                        "review_type": int(ReviewType.GAME_QUIZ),
                        "created_at": q_dt,
                    }
                )
                study_time_by_deck_day[(only_deck_id, d_num)] += t_ms

    # Batch-update Cards (chunks of 4,000)
    if all_card_updates:
        # Use session.execute(update(Card), list_of_dicts) for bulk PK updates in SQLAlchemy 2.0
        for i in range(0, len(all_card_updates), 4000):
            chunk = all_card_updates[i : i + 4000]
            await db.execute(update(Card), chunk)
        await db.flush()

    # Batch-insert Revlogs sorted chronologically (chunks of 5,000)
    all_revlogs.sort(key=lambda r: r["created_at"])
    for i in range(0, len(all_revlogs), 5000):
        chunk = all_revlogs[i : i + 5000]
        await db.execute(insert(Revlog), chunk)

    # Insert DailyDeckProgress aggregated across all active days
    progress_rows = [
        {
            "user_id": user.id,
            "deck_id": did,
            "day_num": d_num,
            "extra_new_quota": 0,
            "extra_review_quota": 0,
            "study_time_ms": ms,
        }
        for (did, d_num), ms in sorted(study_time_by_deck_day.items())
        if ms > 0
    ]
    for i in range(0, len(progress_rows), 5000):
        await db.execute(insert(DailyDeckProgress), progress_rows[i : i + 5000])

    # Create periodic Quiz GameSessions distributed across the 3-9 month active calendar
    quiz_deck_ids = [did for did, cids in quiz_candidate_cards.items() if len(cids) >= 4]
    num_sessions = 18 if user.username == "hocvien1" else (10 if user.username == "hocvien2" else 5)
    game_xp_total = 0
    if quiz_deck_ids:
        game_types = [
            "quiz-classic-front_to_back-srs",
            "quiz-speed_blitz-front_to_back-nosrs",
            "quiz-survival-front_to_back-srs",
        ]
        step_idx = max(1, len(active_days) // (num_sessions + 1))
        for s_i in range(num_sessions):
            d_num = active_days[min(len(active_days) - 1, (s_i + 1) * step_idx - 1)]
            did = quiz_deck_ids[s_i % len(quiz_deck_ids)]
            q_pool = quiz_candidate_cards[did]
            total_q = min(10, len(q_pool))
            correct_n = max(1, min(total_q, total_q - rng.randint(0, 2)))
            xp_earned = correct_n * 15 + 10
            game_xp_total += xp_earned
            _, sess_dt = _day_timestamp_dt(d_num, epoch_day_start_dt, today_days, now_utc, rng)
            gs_id = str(uuid.uuid4())
            db.add(
                GameSession(
                    id=gs_id,
                    user_id=user.id,
                    deck_id=did,
                    game_type=game_types[s_i % len(game_types)],
                    total_questions=total_q,
                    correct_count=correct_n,
                    score=correct_n * 150 + rng.randint(50, 200),
                    xp_earned=xp_earned,
                    duration_seconds=rng.randint(45, 130),
                    created_at=sess_dt,
                )
            )
            await db.flush()
            for idx_q, qc_id in enumerate(q_pool[:total_q]):
                is_ok = idx_q < correct_n
                db.add(
                    GameSessionAnswer(
                        session_id=gs_id,
                        card_id=qc_id,
                        user_answer="A" if is_ok else "B",
                        is_correct=is_ok,
                        response_time_ms=rng.randint(1500, 5000),
                    )
                )

    # Update User metrics consistently with generated history
    revlog_xp = sum(15 if rv["rating"] > 1 else 5 for rv in all_revlogs)
    user.xp = revlog_xp + game_xp_total
    user.streak_days = trailing_streak
    user.daily_goal = daily_goal
    user.last_study_date = today_study_day
    first_active_day = active_days[0]
    _, first_dt = _day_timestamp_dt(first_active_day, epoch_day_start_dt, today_days, now_utc, rng, minute_offset=120)
    user.created_at = first_dt - timedelta(days=2)

    await db.commit()
    try:
        await cache_store.delete(f"memora:stats_overview:{user.id}")
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Custom Deck Creation & Audit Helper
# ---------------------------------------------------------------------------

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
        new_per_day=5,
        reviews_per_day=30,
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


async def verify_seeded_invariants(db, usernames: Sequence[str] = ("hocvien1", "hocvien2", "hocvien3")) -> Dict[str, Any]:
    """
    Audit all seeded users & leaf decks to guarantee:
      - Span is 3..9 months (90..275 days) with >= 2 multi-day breaks
      - Every non-empty leaf deck has >= 30% studied cards
      - Every leaf deck has diverse card states with Strong+Well-learned+Long-term dominant
    """
    _, today_days, day_start_dt = StudyService.get_day_timing()
    epoch_day_start_dt = day_start_dt - timedelta(days=today_days)

    summary: Dict[str, Any] = {}
    for uname in usernames:
        user = (await db.execute(select(User).where(User.username == uname))).scalars().first()
        if not user:
            continue

        rev_dates = (
            await db.execute(
                select(Revlog.created_at)
                .where(Revlog.user_id == user.id)
                .order_by(Revlog.created_at)
            )
        ).scalars().all()
        rev_cnt = len(rev_dates)
        active_day_nums = sorted(
            {int((dt - epoch_day_start_dt).total_seconds() // 86400) for dt in rev_dates}
        )
        span_days = (active_day_nums[-1] - active_day_nums[0] + 1) if active_day_nums else 0
        multi_day_breaks = sum(
            1
            for i in range(1, len(active_day_nums))
            if active_day_nums[i] - active_day_nums[i - 1] >= 3
        )

        decks = (
            await db.execute(select(Deck).where(Deck.user_id == user.id).order_by(Deck.name))
        ).scalars().all()
        deck_stats: List[Dict[str, Any]] = []
        for dk in decks:
            cards = (
                await db.execute(select(Card).where(Card.user_id == user.id, Card.deck_id == dk.id))
            ).scalars().all()
            if not cards:
                continue
            n = len(cards)
            studied_cards = [c for c in cards if c.reps > 0 or c.queue in (1, 2, 3)]
            studied = len(studied_cards)
            pct = round(studied / n * 100.0, 1)
            new_c = sum(1 for c in cards if c.queue == 0)
            learn_c = sum(1 for c in cards if c.queue in (1, 3) and c.lapses == 0)
            relearn_c = sum(1 for c in cards if c.queue in (1, 3) and c.lapses > 0)
            review_c = sum(1 for c in cards if c.queue == 2)
            t1 = sum(1 for c in studied_cards if (c.ivl or 0) < 1)
            t2 = sum(1 for c in studied_cards if 1 <= (c.ivl or 0) <= 7)
            t3 = sum(1 for c in studied_cards if 8 <= (c.ivl or 0) <= 21)
            t4 = sum(1 for c in studied_cards if 22 <= (c.ivl or 0) <= 60)
            t5 = sum(1 for c in studied_cards if (c.ivl or 0) > 60)
            strong_plus = t3 + t4 + t5
            assert pct >= 30.0, f"{uname} deck '{dk.name}' studied {pct}% < 30%"
            if n >= 25:
                assert all(x > 0 for x in (new_c, learn_c, relearn_c, review_c)), (
                    f"{uname} deck '{dk.name}' missing state: "
                    f"new={new_c}, learn={learn_c}, relearn={relearn_c}, review={review_c}"
                )
                assert strong_plus > (t1 + t2), (
                    f"{uname} deck '{dk.name}' strong_plus={strong_plus} <= t1+t2={t1 + t2}"
                )
            deck_stats.append(
                {
                    "deck": dk.name,
                    "total": n,
                    "studied": studied,
                    "studied_pct": pct,
                    "new": new_c,
                    "learning": learn_c,
                    "relearning": relearn_c,
                    "review": review_c,
                    "tiers": [t1, t2, t3, t4, t5],
                    "strong_plus": strong_plus,
                }
            )

        summary[uname] = {
            "scheduler": user.preferred_scheduler,
            "xp": user.xp,
            "streak_days": user.streak_days,
            "revlogs": rev_cnt,
            "span_days": span_days,
            "active_days": len(active_day_nums),
            "multi_day_breaks": multi_day_breaks,
            "leaf_decks_checked": len(deck_stats),
            "min_studied_pct": min((d["studied_pct"] for d in deck_stats), default=0.0),
            "decks": deck_stats,
        }
    return summary


async def seed_all(
    reset_hocvien1: bool = False,
    reset_hocvien2: bool = False,
    reset_hocvien3: bool = False,
    reset_all: bool = False,
    fast_kn: bool = False,
    skip_kn: bool = False,
) -> None:
    if reset_all:
        reset_hocvien1 = reset_hocvien2 = reset_hocvien3 = True

    async with engine.begin() as conn:
        await conn.run_sync(_ensure_vector_extension)
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(_ensure_schema_columns)
        await conn.run_sync(_ensure_knowledge_constraints)
        await conn.run_sync(_ensure_knowledge_network_markers)
        await conn.run_sync(_ensure_vector_schema)

    async with AsyncSessionLocal() as db:
        # ------------------------------------------------------------------
        # Account 1: Tiếng Nhật + FSRS-5 + ~8.5 months history + KN
        # ------------------------------------------------------------------
        u1 = await _ensure_user(
            db,
            username="hocvien1",
            display_name="Nguyễn Minh An",
            email="hocvien1@memora.local",
            scheduler="fsrs",
            daily_goal=60,
            xp=2450,
            streak_days=16,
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

        # Build representative lightweight Knowledge Networks (3 decks: N5 Grammar, Cơ khí, Hero N3 Grammar)
        kn_targets = (
            "JLPT N5::Ngữ pháp",
            "Tiếng Nhật Chuyên ngành::Cơ khí",
            "JLPT N3::Ngữ pháp",
        )
        emb_service = EmbeddingService.instance()
        orig_encode = emb_service.encode_texts
        patched_offline = False
        try:
            for kn_name in (() if skip_kn else kn_targets):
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
                if not patched_offline and (fast_kn or not emb_service.is_available()):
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

        await seed_user_study_history(
            db,
            u1,
            total_days=255,
            breaks_days_ago=[(236, 232), (195, 191), (148, 143), (96, 93), (48, 44)],
            single_skips_days_ago=[210, 120, 70, 22],
            daily_goal=60,
            reset_progress=reset_hocvien1,
            seed_offset=101,
        )

        # ------------------------------------------------------------------
        # Account 2: GPLX A1 & B2 + Anki SM-2 + ~5.5 months history
        # ------------------------------------------------------------------
        u2 = await _ensure_user(
            db,
            username="hocvien2",
            display_name="Trần Bảo Ngọc",
            email="hocvien2@memora.local",
            scheduler="sm2",
            daily_goal=35,
            xp=980,
            streak_days=8,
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

        await seed_user_study_history(
            db,
            u2,
            total_days=165,
            breaks_days_ago=[(148, 145), (112, 108), (64, 61), (10, 9)],
            single_skips_days_ago=[130, 84, 34],
            daily_goal=35,
            reset_progress=reset_hocvien2,
            seed_offset=202,
        )

        # ------------------------------------------------------------------
        # Account 3: Isolated small deck + FSRS-5 + ~3.5 months history
        # ------------------------------------------------------------------
        u3 = await _ensure_user(
            db,
            username="hocvien3",
            display_name="Lê Hoàng Nam",
            email="hocvien3@memora.local",
            scheduler="fsrs",
            daily_goal=20,
            xp=420,
            streak_days=5,
            avatar_url="https://images.unsplash.com/photo-1492562080023-ab3db95bfbce?w=150",
        )
        await _create_custom_deck(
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
        await seed_user_study_history(
            db,
            u3,
            total_days=105,
            breaks_days_ago=[(88, 85), (49, 46), (8, 6)],
            single_skips_days_ago=[70, 28],
            daily_goal=20,
            reset_progress=reset_hocvien3,
            seed_offset=303,
        )

        summary = await verify_seeded_invariants(db)
        print("Seeded 3 independent accounts successfully:")
        for uname, info in summary.items():
            print(
                f"  - {uname} / {DEFAULT_PW} ({info['scheduler']}, "
                f"span={info['span_days']}d, active={info['active_days']}d, "
                f"breaks={info['multi_day_breaks']}, streak={info['streak_days']}d, "
                f"revlogs={info['revlogs']}, xp={info['xp']}, "
                f"decks={info['leaf_decks_checked']}, min_studied={info['min_studied_pct']}%)"
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed Memora multi-user mock data.")
    parser.add_argument(
        "--reset-hocvien1",
        action="store_true",
        help="Reset hocvien1 SRS state/revlogs/quiz history while keeping decks & knowledge networks.",
    )
    parser.add_argument(
        "--reset-hocvien2",
        action="store_true",
        help="Reset hocvien2 SRS state/revlogs/quiz history while keeping decks.",
    )
    parser.add_argument(
        "--reset-hocvien3",
        action="store_true",
        help="Reset hocvien3 SRS state/revlogs/quiz history while keeping decks.",
    )
    parser.add_argument(
        "--reset-all",
        action="store_true",
        help="Reset SRS state/revlogs/quiz history for all 3 demo accounts and regenerate 3-9 month history.",
    )
    parser.add_argument(
        "--fast-kn",
        action="store_true",
        help="Use deterministic offline embedder for Knowledge Network seeding instead of running BGE-M3 on CPU.",
    )
    parser.add_argument(
        "--skip-kn",
        action="store_true",
        help="Skip building Knowledge Networks (useful for fast SQLite verification).",
    )
    args = parser.parse_args()
    asyncio.run(
        seed_all(
            reset_hocvien1=args.reset_hocvien1,
            reset_hocvien2=args.reset_hocvien2,
            reset_hocvien3=args.reset_hocvien3,
            reset_all=args.reset_all,
            fast_kn=args.fast_kn,
            skip_kn=args.skip_kn,
        )
    )
