"""
Knowledge-driven study ordering.

When the user studies a deck with the "knowledge network" mode, only the
*new* cards are reordered: the learning and review queues keep following the
Anki/FSRS scheduler untouched, so the two systems never conflict.

The new card is picked as follows:

1. Look for an edge between a card the user has already studied and a card
   that is still new. The new card of the strongest relation wins, so the
   learner meets the closest relative of what they just learned.
2. If no such edge exists - every relative has already been studied, or the
   card has no relation at all - fall back to any unlearned card of the deck.
"""

from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ...models.card import Card, Note
from ...models.knowledge import KnowledgeEdge
from ...models.notetype import Notetype
from ..deck_service import DeckService
from .embedding import clean_text

# Eager loading is mandatory here: the returned card is rendered by the study
# service, which accesses card.note / card.deck. A lazy load would trigger a
# synchronous IO call inside the async event loop (MissingGreenlet).
_CARD_LOAD_OPTS = (
    selectinload(Card.note).selectinload(Note.notetype).selectinload(Notetype.templates),
    selectinload(Card.note).selectinload(Note.notetype).selectinload(Notetype.fields),
    selectinload(Card.deck),
)


class KnowledgeStudyOrder:
    """
    New-card ordering driven by the knowledge graph.
    """

    @staticmethod
    async def next_new_card(
        db: AsyncSession,
        user_id: str,
        deck_id: int,
    ) -> Optional[Card]:
        """
        Return the next new card of a deck according to the knowledge graph.

        Returns ``None`` when the deck has no new card left.
        """
        card, _ = await KnowledgeStudyOrder.next_new_card_with_reason(db, user_id, deck_id)
        return card

    @staticmethod
    async def next_new_card_with_reason(
        db: AsyncSession,
        user_id: str,
        deck_id: int,
    ) -> Tuple[Optional[Card], Optional[Dict[str, Any]]]:
        """
        Return ``(next_new_card, ai_reason)`` where ``ai_reason`` describes which
        previously studied card and cosine similarity triggered this selection.
        """
        deck_ids = await DeckService.get_deck_and_child_ids(db, user_id, deck_id)

        # --- Candidate new cards of the deck ----------------------------
        new_cards_stmt = (
            select(Card)
            .options(*_CARD_LOAD_OPTS)
            .where(
                Card.user_id == user_id,
                Card.deck_id.in_(deck_ids),
                Card.queue == 0,
            )
            .order_by(Card.due, Card.id)
        )
        new_cards = (await db.execute(new_cards_stmt)).scalars().all()
        if not new_cards:
            return None, None

        new_card_ids = {c.id for c in new_cards}

        # --- Edges of this deck ----------------------------------------
        edge_stmt = select(KnowledgeEdge).where(
            KnowledgeEdge.user_id == user_id,
            KnowledgeEdge.deck_id == deck_id,
        )
        edges = (await db.execute(edge_stmt)).scalars().all()
        if not edges:
            return new_cards[0], None

        # --- Cards the user has already studied -------------------------
        studied_ids = await KnowledgeStudyOrder._studied_card_ids(db, user_id, deck_ids)
        if not studied_ids:
            return new_cards[0], None

        # --- Strongest relation between a studied and a new card ---------
        best_new_id: Optional[int] = None
        best_studied_id: Optional[int] = None
        best_similarity: float = -1.0
        for edge in edges:
            src, dst = edge.source_card_id, edge.target_card_id
            sim = edge.similarity or 0.0
            for studied_id, candidate_id in ((src, dst), (dst, src)):
                if studied_id in studied_ids and candidate_id in new_card_ids:
                    if sim > best_similarity:
                        best_similarity = sim
                        best_new_id = candidate_id
                        best_studied_id = studied_id
                    break

        if best_new_id is not None:
            for card in new_cards:
                if card.id == best_new_id:
                    reason = None
                    if best_studied_id is not None:
                        src_card = (
                            await db.execute(
                                select(Card)
                                .options(selectinload(Card.note))
                                .where(Card.id == best_studied_id)
                            )
                        ).scalars().first()
                        src_label = ""
                        if src_card and src_card.note and src_card.note.fields:
                            src_label = clean_text(src_card.note.fields[0])
                        if len(src_label) > 48:
                            src_label = src_label[:47].rstrip() + "…"
                        reason = {
                            "related_card_id": best_studied_id,
                            "related_label": src_label or f"Thẻ #{best_studied_id}",
                            "similarity": round(float(best_similarity), 4),
                        }
                    return card, reason

        # --- Fallback: any unlearned card of the deck -------------------
        return new_cards[0], None

    @staticmethod
    async def _studied_card_ids(
        db: AsyncSession,
        user_id: str,
        deck_ids: List[int],
    ) -> set:
        """
        Cards the user has already seen at least once.

        A card counts as studied when it has review repetitions or when it
        left the "new" queue (learning, review, relearning).
        """
        stmt = select(Card.id).where(
            Card.user_id == user_id,
            Card.deck_id.in_(deck_ids),
            (Card.reps > 0) | (Card.queue.in_([1, 2, 3])),
        )
        rows = (await db.execute(stmt)).scalars().all()
        return set(rows)
