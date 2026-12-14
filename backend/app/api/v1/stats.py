"""
Analytics and Statistics Endpoints.
Provides overview metrics, 14-day review activity trends, weak card counts,
and per-deck interval/status analytics.
"""

from typing import Dict, Any, List, Optional
import re
from datetime import datetime, timezone, timedelta, date
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
from sqlalchemy import func, and_, or_, case

from ...db.session import get_db
from ...models.user import User
from ...models.deck import Deck, DailyDeckProgress
from ...models.card import Card, Revlog
from ...core.deps import get_current_user
from ...core.config import settings
from ...core.cache import cache_store
from ...services.deck_service import DeckService
from ...services.study_service import StudyService

router = APIRouter(prefix="/stats", tags=["stats"])


def _build_14d_activity(revlogs: List[Any], today_day_num: int) -> List[Dict[str, Any]]:
    """Bucket revlog rows into 14 local study days (4:00 AM UTC+7 rollover)."""
    buckets: Dict[int, Dict[str, int]] = {}
    for d in range(today_day_num - 13, today_day_num + 1):
        buckets[d] = {"success": 0, "fail": 0}

    tz_offset = 7 * 3600
    rollover_offset = 4 * 3600
    for rating, created_at in revlogs:
        if not created_at:
            continue
        ts = int(created_at.replace(tzinfo=timezone.utc).timestamp())
        d_num = (ts + tz_offset - rollover_offset) // 86400
        if d_num in buckets:
            if rating > 1:
                buckets[d_num]["success"] += 1
            else:
                buckets[d_num]["fail"] += 1

    series: List[Dict[str, Any]] = []
    epoch = date(1970, 1, 1)
    for d_num in range(today_day_num - 13, today_day_num + 1):
        dt = epoch + timedelta(days=d_num)
        b = buckets[d_num]
        series.append(
            {
                "date": dt.strftime("%d/%m"),
                "iso_date": dt.isoformat(),
                "success": b["success"],
                "fail": b["fail"],
                "total": b["success"] + b["fail"],
            }
        )
    return series


@router.get("/overview")
async def get_overview_stats(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve bento dashboard statistics: streak, XP, due cards, weak cards, and 14-day trend."""
    cache_key = f"memora:stats_overview:{user.id}"
    if settings.REDIS_URL:
        cached = await cache_store.get_json(cache_key)
        if cached is not None:
            return cached

    now_ts, today_days, day_start_dt = StudyService.get_day_timing()

    stmt = (
        select(Card.queue, func.count(Card.id))
        .where(Card.user_id == user.id)
        .group_by(Card.queue)
    )
    rows = (await db.execute(stmt)).all()

    new_count = 0
    learn_count = 0
    mature_count = 0
    total_cards = 0

    for queue, cnt in rows:
        total_cards += cnt
        if queue == 0:
            new_count += cnt
        elif queue in (1, 3):
            learn_count += cnt
        elif queue == 2:
            mature_count += cnt

    # Retention rate from revlogs (last 30 days)
    thirty_days_ago = datetime.utcnow() - timedelta(days=30)
    rev_stmt = (
        select(Revlog.rating, func.count(Revlog.id))
        .where(Revlog.user_id == user.id, Revlog.created_at >= thirty_days_ago)
        .group_by(Revlog.rating)
    )
    rev_rows = (await db.execute(rev_stmt)).all()

    total_reviews = sum(cnt for _, cnt in rev_rows)
    success_reviews = sum(cnt for rating, cnt in rev_rows if rating > 1)
    retention_rate = round((success_reviews / total_reviews * 100.0), 1) if total_reviews > 0 else None

    # Reviews completed today
    reviews_today = (
        await db.execute(
            select(func.count(Revlog.id)).where(
                Revlog.user_id == user.id, Revlog.created_at >= day_start_dt
            )
        )
    ).scalar() or 0

    # Study time today (seconds)
    study_ms_today = (
        await db.execute(
            select(func.coalesce(func.sum(DailyDeckProgress.study_time_ms), 0)).where(
                DailyDeckProgress.user_id == user.id,
                DailyDeckProgress.day_num == today_days,
            )
        )
    ).scalar() or 0

    # Effective streak aligned with 4:00 AM study day
    study_day = date(1970, 1, 1) + timedelta(days=today_days)
    effective_streak = user.streak_days
    if not user.last_study_date or user.last_study_date < study_day - timedelta(days=1):
        effective_streak = 0
        if user.streak_days != 0:
            user.streak_days = 0
            await db.commit()

    # Due today (review + learning)
    due_today = (
        await db.execute(
            select(func.count(Card.id)).where(
                Card.user_id == user.id, Card.queue == 2, Card.due <= today_days
            )
        )
    ).scalar() or 0

    # Weak cards count
    weak_cards_count = (
        await db.execute(
            select(func.count(Card.id)).where(
                Card.user_id == user.id,
                Card.queue != -1,
                StudyService.weak_cards_condition(user.id),
            )
        )
    ).scalar() or 0

    # 14-day review activity
    fourteen_days_ago = datetime.utcnow() - timedelta(days=15)
    act_rows = (
        await db.execute(
            select(Revlog.rating, Revlog.created_at).where(
                Revlog.user_id == user.id,
                Revlog.created_at >= fourteen_days_ago,
            )
        )
    ).all()
    daily_activity_14d = _build_14d_activity(act_rows, today_days)

    daily_target = user.daily_goal or 50

    payload = {
        "user": {
            "name": user.display_name,
            "username": user.username,
            "email": user.email,
            "avatar_url": user.avatar_url,
            "streak_days": effective_streak,
            "xp": user.xp,
            "preferred_scheduler": user.preferred_scheduler,
        },
        "daily_goal": {
            "completed": reviews_today,
            "target": daily_target,
        },
        "due_count": due_today + learn_count,
        "weak_cards_count": weak_cards_count,
        "study_time_today_seconds": int(study_ms_today // 1000),
        "total_cards": total_cards,
        "mature_cards": mature_count,
        "learning_cards": learn_count,
        "new_cards": new_count,
        "retention_rate": retention_rate,
        "daily_activity_14d": daily_activity_14d,
    }
    if settings.REDIS_URL:
        await cache_store.set_json(cache_key, payload, ttl_seconds=15)
    return payload


def _clean_plain_text(html: Optional[str]) -> str:
    if not html:
        return ""
    s = re.sub(r"\[sound:[^\]]*\]", "", html, flags=re.IGNORECASE)
    s = re.sub(r"<[^>]+>", "", s)
    return re.sub(r"\s+", " ", s).strip()


@router.get("/deck/{deck_id}")
async def get_deck_stats(
    deck_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Comprehensive Deck Statistics:
    - 4 KPI cards: Total cards, study progress %, retention %, review count & avg.
    - Disjoint 4-state status distribution + independent weak/starred counts.
    - 14-day review activity trend & interval maturity distribution.
    - Learned cards matrix (5 memory tiers).
    """
    deck_stmt = select(Deck).where(Deck.id == deck_id, Deck.user_id == user.id)
    deck = (await db.execute(deck_stmt)).scalars().first()
    if not deck:
        raise HTTPException(status_code=404, detail="Không tìm thấy bộ thẻ.")

    child_ids = await DeckService.get_deck_and_child_ids(db, user.id, deck_id)
    _, today_days, _ = StudyService.get_day_timing()

    base_filter = and_(Card.user_id == user.id, Card.deck_id.in_(child_ids))
    is_studied = or_(Card.reps > 0, Card.queue.in_([1, 2, 3]))
    ivl_col = func.coalesce(Card.ivl, 0)

    agg_stmt = select(
        func.count(Card.id).label("total_cards"),
        func.sum(case((Card.queue == 0, 1), else_=0)).label("new_count"),
        func.sum(case((and_(Card.queue.in_([1, 3]), Card.lapses == 0), 1), else_=0)).label("learning_count"),
        func.sum(case((Card.queue == 2, 1), else_=0)).label("review_count"),
        func.sum(case((and_(Card.queue.in_([1, 3]), Card.lapses > 0), 1), else_=0)).label("relearning_count"),
        func.sum(case((Card.queue == -1, 1), else_=0)).label("suspended_count"),
        func.sum(case((Card.lapses >= 4, 1), else_=0)).label("leech_count"),
        func.sum(case((func.coalesce(Card.flags, 0) > 0, 1), else_=0)).label("starred_count"),
        func.sum(case((is_studied, 1), else_=0)).label("studied_count"),
        func.sum(case((and_(is_studied, ivl_col < 1), 1), else_=0)).label("tier1"),
        func.sum(case((and_(is_studied, ivl_col >= 1, ivl_col <= 7), 1), else_=0)).label("tier2"),
        func.sum(case((and_(is_studied, ivl_col > 7, ivl_col <= 21), 1), else_=0)).label("tier3"),
        func.sum(case((and_(is_studied, ivl_col > 21, ivl_col <= 60), 1), else_=0)).label("tier4"),
        func.sum(case((and_(is_studied, ivl_col > 60), 1), else_=0)).label("tier5"),
    ).where(base_filter)

    agg_row = (await db.execute(agg_stmt)).one()

    total_cards = int(agg_row.total_cards or 0)
    new_count = int(agg_row.new_count or 0)
    learning_count = int(agg_row.learning_count or 0)
    review_count = int(agg_row.review_count or 0)
    relearning_count = int(agg_row.relearning_count or 0)
    suspended_count = int(agg_row.suspended_count or 0)
    leech_count = int(agg_row.leech_count or 0)
    starred_count = int(agg_row.starred_count or 0)
    studied_count = int(agg_row.studied_count or 0)

    tier_counts = {
        "tier1": int(agg_row.tier1 or 0),
        "tier2": int(agg_row.tier2 or 0),
        "tier3": int(agg_row.tier3 or 0),
        "tier4": int(agg_row.tier4 or 0),
        "tier5": int(agg_row.tier5 or 0),
    }

    learned_matrix = []
    if studied_count > 0:
        learned_stmt = (
            select(Card)
            .options(selectinload(Card.note))
            .where(and_(base_filter, is_studied))
            .order_by(Card.ivl.desc(), Card.reps.desc())
            .limit(300)
        )
        learned_cards = (await db.execute(learned_stmt)).scalars().all()
        for c in learned_cards:
            ivl = c.ivl or 0
            if ivl < 1:
                tier = 1
            elif ivl <= 7:
                tier = 2
            elif ivl <= 21:
                tier = 3
            elif ivl <= 60:
                tier = 4
            else:
                tier = 5

            note_field0 = (
                c.note.fields[0]
                if (c.note and c.note.fields and len(c.note.fields) > 0)
                else f"Thẻ #{c.id}"
            )
            front_clean = _clean_plain_text(note_field0)
            if not front_clean and c.note and c.note.fields and len(c.note.fields) > 1:
                front_clean = _clean_plain_text(c.note.fields[1])
            learned_matrix.append({
                "card_id": c.id,
                "front_text": front_clean or f"Thẻ #{c.id}",
                "ivl": c.ivl,
                "reps": c.reps,
                "lapses": c.lapses,
                "tier": tier,
            })

    progress_percent = round((studied_count / max(1, total_cards)) * 100, 1)

    total_reviews = 0
    success_reviews = 0
    daily_activity_14d: List[Dict[str, Any]] = []
    if child_ids:
        rev_stmt = (
            select(Revlog.rating, func.count(Revlog.id))
            .join(Card, Revlog.card_id == Card.id)
            .where(
                Revlog.user_id == user.id,
                Card.user_id == user.id,
                Card.deck_id.in_(child_ids),
            )
            .group_by(Revlog.rating)
        )
        rev_rows = (await db.execute(rev_stmt)).all()
        total_reviews = sum(cnt for _, cnt in rev_rows)
        success_reviews = sum(cnt for rating, cnt in rev_rows if rating > 1)

        fourteen_days_ago = datetime.utcnow() - timedelta(days=15)
        act_rows = (
            await db.execute(
                select(Revlog.rating, Revlog.created_at)
                .join(Card, Revlog.card_id == Card.id)
                .where(
                    Revlog.user_id == user.id,
                    Card.user_id == user.id,
                    Card.deck_id.in_(child_ids),
                    Revlog.created_at >= fourteen_days_ago,
                )
            )
        ).all()
        daily_activity_14d = _build_14d_activity(act_rows, today_days)

    fail_reviews = total_reviews - success_reviews
    retention_rate = round((success_reviews / max(1, total_reviews)) * 100, 1) if total_reviews > 0 else 0.0
    avg_reviews = round(total_reviews / max(1, total_cards), 1)

    return {
        "deck": {
            "id": deck.id,
            "name": deck.name,
            "description": deck.description or "",
        },
        "overview": {
            "total_cards": total_cards,
            "studied_cards": studied_count,
            "progress_percent": progress_percent,
            "retention_rate": retention_rate,
            "success_reviews": success_reviews,
            "fail_reviews": fail_reviews,
            "total_reviews": total_reviews,
            "avg_reviews_per_card": avg_reviews,
        },
        "distribution": {
            "new": new_count,
            "learning": learning_count,
            "review": review_count,
            "relearning": relearning_count,
            "suspended": suspended_count,
            "leeches": leech_count,
            "starred": starred_count,
        },
        "daily_activity_14d": daily_activity_14d,
        "learned": {
            "total_learned": studied_count,
            "total_cards": total_cards,
            "tier_counts": tier_counts,
            "cards": learned_matrix,
        },
    }
