"""
Deck Management and Hierarchy Tree Construction Service.
"""

from typing import List, Dict, Optional
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import func, and_

from ..models.user import User
from ..models.deck import Deck, DeckConfig, DailyDeckProgress
from ..models.card import Card, Revlog
from ..anki_core.models import ReviewType
from ..schemas.deck import DeckTreeResponse, DeckCountSchema, DeckGoalSummary


def _day_timing_utc7() -> tuple[int, int, datetime]:
    now_ts = int(datetime.now(timezone.utc).timestamp())
    tz_offset = 7 * 3600
    rollover_offset = 4 * 3600
    day_num = (now_ts + tz_offset - rollover_offset) // 86400
    today_start_utc_ts = day_num * 86400 + rollover_offset - tz_offset
    return now_ts, day_num, datetime.utcfromtimestamp(today_start_utc_ts)


class DeckService:

    @staticmethod
    async def get_deck_and_child_ids(db: AsyncSession, user_id: str, deck_id: int) -> List[int]:
        """
        Retrieve deck_id and all its descendant subdeck IDs.
        Matches Anki's deck_and_child_ids behavior: any deck whose name starts with 'ParentName::'.
        """
        stmt = select(Deck).where(Deck.id == deck_id, Deck.user_id == user_id)
        res = await db.execute(stmt)
        parent_deck = res.scalars().first()
        if not parent_deck:
            return [deck_id]

        prefix = f"{parent_deck.name}::%"
        children_stmt = select(Deck.id).where(
            Deck.user_id == user_id,
            (Deck.id == deck_id) | (Deck.name.like(prefix)),
        )
        children_res = await db.execute(children_stmt)
        return list(children_res.scalars().all())

    @staticmethod
    async def get_user_decks_tree(db: AsyncSession, user_id: str) -> List[DeckTreeResponse]:
        """
        Fetch all user decks and construct an N-level nested hierarchy based on '::' delimiters.
        Rolls up raw card counts and computes Anki-compliant daily remaining study counts
        aligned with DeckConfig, DailyDeckProgress, and 4:00 AM UTC+7 rollover.
        """
        user = await db.get(User, user_id)
        default_fsrs = (user.preferred_scheduler == "fsrs") if user else True

        decks = (
            await db.execute(select(Deck).where(Deck.user_id == user_id).order_by(Deck.name))
        ).scalars().all()
        if not decks:
            return []

        now_ts, today_days, day_start_dt = _day_timing_utc7()
        learn_ahead_ts = now_ts + 20 * 60

        # Load configs and today's bonus records
        configs_list = (
            await db.execute(select(DeckConfig).where(DeckConfig.user_id == user_id))
        ).scalars().all()
        configs_by_id: Dict[int, DeckConfig] = {c.id: c for c in configs_list}

        progress_rows = (
            await db.execute(
                select(DailyDeckProgress).where(
                    DailyDeckProgress.user_id == user_id,
                    DailyDeckProgress.day_num == today_days,
                )
            )
        ).scalars().all()
        extra_new_by_deck: Dict[int, int] = {
            p.deck_id: (p.extra_new_quota or 0) for p in progress_rows
        }
        extra_rev_by_deck: Dict[int, int] = {
            p.deck_id: (p.extra_review_quota or 0) for p in progress_rows
        }

        # Direct raw card counts per deck (excluding suspended cards from due/learning)
        count_stmt = (
            select(
                Card.deck_id,
                Card.queue,
                Card.due,
                func.count(Card.id).label("cnt"),
            )
            .where(Card.user_id == user_id)
            .group_by(Card.deck_id, Card.queue, Card.due)
        )
        card_rows = (await db.execute(count_stmt)).all()

        deck_counts: Dict[int, Dict[str, int]] = {}
        for did, queue, due, cnt in card_rows:
            if did not in deck_counts:
                deck_counts[did] = {"new": 0, "learning": 0, "due": 0, "total": 0}
            deck_counts[did]["total"] += cnt
            if queue == 0:
                deck_counts[did]["new"] += cnt
            elif (queue == 1 and due <= learn_ahead_ts) or (queue == 3 and due <= today_days):
                deck_counts[did]["learning"] += cnt
            elif queue == 2 and due <= today_days:
                deck_counts[did]["due"] += cnt

        # New cards introduced today per deck
        first_seen_sub = (
            select(
                Card.deck_id.label("deck_id"),
                Revlog.card_id.label("card_id"),
                func.min(Revlog.created_at).label("first_seen"),
            )
            .join(Card, Card.id == Revlog.card_id)
            .where(
                Revlog.user_id == user_id,
                Card.user_id == user_id,
                Revlog.review_type != int(ReviewType.GAME_QUIZ),
            )
            .group_by(Card.deck_id, Revlog.card_id)
            .subquery()
        )
        new_done_rows = (
            await db.execute(
                select(first_seen_sub.c.deck_id, func.count())
                .where(first_seen_sub.c.first_seen >= day_start_dt)
                .group_by(first_seen_sub.c.deck_id)
            )
        ).all()
        new_done_by_deck: Dict[int, int] = {did: int(cnt) for did, cnt in new_done_rows}

        # Reviews completed today per deck
        rev_done_rows = (
            await db.execute(
                select(Card.deck_id, func.count(Revlog.id))
                .join(Card, Card.id == Revlog.card_id)
                .where(
                    Revlog.user_id == user_id,
                    Card.user_id == user_id,
                    Revlog.created_at >= day_start_dt,
                    Revlog.review_type == int(ReviewType.REVIEW),
                )
                .group_by(Card.deck_id)
            )
        ).all()
        rev_done_by_deck: Dict[int, int] = {did: int(cnt) for did, cnt in rev_done_rows}

        decks_by_name: Dict[str, Deck] = {d.name: d for d in decks}

        def resolve_config(full_name: str) -> tuple[Optional[DeckConfig], bool]:
            d = decks_by_name.get(full_name)
            if d and d.config_id and d.config_id in configs_by_id:
                return configs_by_id[d.config_id], True
            parts = full_name.split("::")
            while len(parts) > 1:
                parts.pop()
                parent = decks_by_name.get("::".join(parts))
                if parent and parent.config_id and parent.config_id in configs_by_id:
                    return configs_by_id[parent.config_id], False
            return None, False

        nodes_by_name: Dict[str, DeckTreeResponse] = {}
        subtree_stats: Dict[int, Dict[str, int]] = {}

        for d in decks:
            c = deck_counts.get(d.id, {"new": 0, "learning": 0, "due": 0, "total": 0})
            subtree_stats[d.id] = {
                "new_done": new_done_by_deck.get(d.id, 0),
                "rev_done": rev_done_by_deck.get(d.id, 0),
            }
            leaf_name = d.name.rsplit("::", 1)[-1] if "::" in d.name else d.name
            nodes_by_name[d.name] = DeckTreeResponse(
                id=d.id,
                name=leaf_name,
                description=d.description or "",
                is_collapsed=d.is_collapsed,
                total_cards=c["total"],
                raw_counts=DeckCountSchema(new=c["new"], learning=c["learning"], due=c["due"]),
                counts=DeckCountSchema(new=c["new"], learning=c["learning"], due=c["due"]),
                children=[],
            )

        root_nodes: List[DeckTreeResponse] = []
        full_name_by_id: Dict[int, str] = {d.id: d.name for d in decks}

        for full_name, node in nodes_by_name.items():
            if "::" in full_name:
                parent_name = full_name.rsplit("::", 1)[0]
                if parent_name in nodes_by_name:
                    nodes_by_name[parent_name].children.append(node)
                    continue
            root_nodes.append(node)

        def roll_up_totals(curr: DeckTreeResponse) -> None:
            for child in curr.children:
                roll_up_totals(child)
                curr.total_cards += child.total_cards
                curr.raw_counts.new += child.raw_counts.new
                curr.raw_counts.learning += child.raw_counts.learning
                curr.raw_counts.due += child.raw_counts.due
                subtree_stats[curr.id]["new_done"] += subtree_stats[child.id]["new_done"]
                subtree_stats[curr.id]["rev_done"] += subtree_stats[child.id]["rev_done"]

            cfg, is_custom = resolve_config(full_name_by_id[curr.id])
            new_per_day = cfg.new_per_day if cfg else 20
            reviews_per_day = cfg.reviews_per_day if cfg else 200
            fsrs_enabled = cfg.fsrs_enabled if cfg else default_fsrs
            extra_new = extra_new_by_deck.get(curr.id, 0)
            extra_rev = extra_rev_by_deck.get(curr.id, 0)

            new_done = subtree_stats[curr.id]["new_done"]
            rev_done = subtree_stats[curr.id]["rev_done"]

            rem_new_quota = max(0, new_per_day + extra_new - new_done)
            rem_rev_quota = max(0, reviews_per_day + extra_rev - rev_done)

            curr.counts = DeckCountSchema(
                new=min(curr.raw_counts.new, rem_new_quota),
                learning=curr.raw_counts.learning,
                due=min(curr.raw_counts.due, rem_rev_quota),
            )
            curr.daily_goal = DeckGoalSummary(
                new_per_day=new_per_day,
                reviews_per_day=reviews_per_day,
                new_done_today=new_done,
                review_done_today=rev_done,
                extra_new_today=extra_new,
                fsrs_enabled=fsrs_enabled,
                is_custom_config=is_custom,
            )

        for root in root_nodes:
            roll_up_totals(root)

        return root_nodes
