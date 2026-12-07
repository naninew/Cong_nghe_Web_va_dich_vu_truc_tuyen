import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import func, select

from app.db.session import AsyncSessionLocal
from app.models.card import Card
from app.models.deck import Deck
from app.models.knowledge import KnowledgeEdge, KnowledgeNetwork
from app.services.deck_service import DeckService


async def main():
    async with AsyncSessionLocal() as db:
        decks = (await db.execute(select(Deck).order_by(Deck.name))).scalars().all()
        for d in decks:
            scope = await DeckService.get_deck_and_child_ids(db, d.user_id, d.id)
            n = (
                await db.execute(
                    select(func.count(Card.id)).where(
                        Card.user_id == d.user_id, Card.deck_id.in_(scope)
                    )
                )
            ).scalar() or 0
            edges = (
                await db.execute(
                    select(func.count(KnowledgeEdge.id)).where(
                        KnowledgeEdge.deck_id == d.id
                    )
                )
            ).scalar() or 0
            net = (
                await db.execute(
                    select(func.count(KnowledgeNetwork.id)).where(
                        KnowledgeNetwork.deck_id == d.id
                    )
                )
            ).scalar() or 0
            print(
                f"{d.name[:60]:62} scope_decks={len(scope):3} cards={n:6} edges={edges:6} marker={net}"
            )


asyncio.run(main())
