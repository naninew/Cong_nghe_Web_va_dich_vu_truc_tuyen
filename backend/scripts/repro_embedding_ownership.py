"""
Verify the embedding-ownership model of "Cách 2".

Scenario: a child deck is built first (the vector stays attached to the
child), then the parent deck is built. Question: can the child deck still be
read afterwards, and can the parent find the child's card through its own
scope?

Everything runs inside a transaction that is rolled back at the end, so the
development database is left untouched.
"""

import asyncio
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import select, update

from app.db.session import AsyncSessionLocal
from app.models.knowledge import CardEmbedding
from app.services.kn.vector_store import VectorStore

CHILD = 8902334690099      # "Điện xe máy" - the deck that was actually built
PARENT = 1133729160358    # "Tiếng Nhật Tổng Hợp" - the parent deck


async def main() -> int:
    async with AsyncSessionLocal() as db:
        row = (await db.execute(select(CardEmbedding.user_id).limit(1))).first()
        if row is None:
            print("No embedding in the database.")
            return 1
        user_id = row[0]

        store = VectorStore(db)
        before = await store.count_for_deck(user_id, [CHILD])
        print(f"1. Trước khi xây cha: count_for_deck(con) = {before}")

        # What "Cách 1" used to do: the deck_id of the existing rows was
        # overwritten when the parent was built.
        await db.execute(
            update(CardEmbedding)
            .where(CardEmbedding.deck_id == CHILD)
            .values(deck_id=PARENT)
        )
        await db.flush()

        after = await store.count_for_deck(user_id, [CHILD])
        print(f"2. Sau khi xây cha:    count_for_deck(con) = {after}")

        # But the parent can still reach the card through its own scope.
        scope_ids, _matrix = await store.all_embeddings(user_id, [PARENT, CHILD])
        print(f"3. all_embeddings(cha+con) trả về {len(scope_ids)} vector")

        # Roll back: the dev database must stay as it was.
        await db.rollback()
        restored = await store.count_for_deck(user_id, [CHILD])
        print(f"4. Sau rollback:        count_for_deck(con) = {restored}")

        if before > 0 and after == 0:
            print("\n=> BUG XAC NHAN: xay cha da lam con khong doc duoc mang nua.")
            return 1
        print("\n=> Khong co bug.")
        return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
