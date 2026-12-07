"""
Vector Store for the Knowledge Network.

Stores the dense semantic vector of every flashcard and performs the KNN
search that materialises the knowledge graph edges.

On PostgreSQL the search is delegated to pgvector (``<=>`` cosine distance +
HNSW index). On any other dialect (the SQLite test database) the same
semantics are reproduced with a numpy brute-force cosine search so the whole
feature stays testable without a PostgreSQL server.
"""

from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
from sqlalchemy import delete, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from ...core.config import settings
from ...models.knowledge import CardEmbedding


def vector_to_pg_string(vector: Optional[Sequence[float]]) -> str:
    """Render a float vector as the ``[1,2,3]`` literal pgvector expects."""
    if not vector:
        return "[]"
    return "[" + ",".join(f"{float(v):.8g}" for v in vector) + "]"


class VectorStore:
    """
    Read/write access to the ``card_embeddings`` table.
    """

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    @property
    def _is_postgres(self) -> bool:
        return self.db.bind is not None and self.db.bind.dialect.name == "postgresql"

    # --- Writing ----------------------------------------------------------

    async def upsert_cards(
        self,
        user_id: str,
        deck_id: int,
        items: Sequence[Dict],
        model_name: str,
    ) -> int:
        """
        Insert or update embeddings for the given cards.

        ``items`` is a sequence of dicts with the keys:
            card_id, note_id, content_hash, vector, deck_id

        ``deck_id`` is the deck the card physically belongs to, NOT the deck
        whose network is being built: the semantic vector of a card does not
        depend on the scope it was compared in, so it is stored once and
        reused by every scope that contains the card.

        Cards whose ``content_hash`` is unchanged are skipped, so rebuilding a
        deck only re-embeds what actually changed.

        Returns the number of cards written.
        """
        if not items:
            return 0

        card_ids = [int(it["card_id"]) for it in items]
        existing_stmt = select(CardEmbedding).where(
            CardEmbedding.user_id == user_id,
            CardEmbedding.card_id.in_(card_ids),
        )
        existing = (await self.db.execute(existing_stmt)).scalars().all()
        by_card_id = {row.card_id: row for row in existing}

        written = 0
        for item in items:
            card_id = int(item["card_id"])
            content_hash = item["content_hash"]
            vector = [float(v) for v in item["vector"]]
            # Fall back to the build scope when the caller did not provide the
            # card's own deck.
            owner_deck_id = int(item.get("deck_id") or deck_id)

            row = by_card_id.get(card_id)
            if row is not None:
                if row.content_hash == content_hash and row.model == model_name:
                    continue  # unchanged, keep the stored vector
                row.content_hash = content_hash
                row.model = model_name
                row.embedding = vector
                row.deck_id = owner_deck_id
                row.note_id = int(item["note_id"])
                written += 1
            else:
                self.db.add(
                    CardEmbedding(
                        user_id=user_id,
                        deck_id=owner_deck_id,
                        card_id=card_id,
                        note_id=int(item["note_id"]),
                        content_hash=content_hash,
                        model=model_name,
                        embedding=vector,
                    )
                )
                written += 1

        await self.db.commit()
        return written

    async def delete_cards(self, user_id: str, card_ids: Sequence[int]) -> int:
        """Remove embeddings of cards that no longer exist."""
        if not card_ids:
            return 0
        stmt = delete(CardEmbedding).where(
            CardEmbedding.user_id == user_id,
            CardEmbedding.card_id.in_([int(c) for c in card_ids]),
        )
        result = await self.db.execute(stmt)
        await self.db.commit()
        return result.rowcount or 0

    # --- Reading ----------------------------------------------------------

    async def get_by_card_ids(
        self, user_id: str, card_ids: Sequence[int]
    ) -> Dict[int, List[float]]:
        """Fetch the stored vectors of the given cards, keyed by card id."""
        if not card_ids:
            return {}
        stmt = select(CardEmbedding).where(
            CardEmbedding.user_id == user_id,
            CardEmbedding.card_id.in_([int(c) for c in card_ids]),
        )
        rows = (await self.db.execute(stmt)).scalars().all()
        return {row.card_id: list(row.embedding or []) for row in rows}

    async def all_embeddings(
        self,
        user_id: str,
        deck_ids: Sequence[int],
    ) -> Tuple[List[int], np.ndarray]:
        """
        Return the embeddings of a network scope as (card_ids, matrix).

        The matrix is L2-normalised so that a dot product equals the cosine
        similarity.

        ``deck_ids`` is the scope of the network: the deck that was built plus
        its subdecks. Because every vector is attached to the deck its card
        really belongs to, filtering on those decks yields exactly the cards
        of the scope - and it keeps the pgvector index usable.
        """
        scope = [int(d) for d in deck_ids]
        if not scope:
            return [], np.zeros((0, settings.EMBEDDING_DIM), dtype=np.float32)

        stmt = select(CardEmbedding).where(
            CardEmbedding.user_id == user_id,
            CardEmbedding.deck_id.in_(scope),
        )
        rows = (await self.db.execute(stmt)).scalars().all()
        if not rows:
            return [], np.zeros((0, settings.EMBEDDING_DIM), dtype=np.float32)

        ids = [row.card_id for row in rows]
        matrix = np.asarray([list(row.embedding or []) for row in rows], dtype=np.float32)
        return ids, _normalize(matrix)

    async def count_for_deck(
        self,
        user_id: str,
        deck_ids: Sequence[int],
    ) -> int:
        """
        Number of cards embedded in a network scope.

        ``deck_ids`` is the scope of the network: the deck that was built plus
        its subdecks.
        """
        scope = [int(d) for d in deck_ids]
        if not scope:
            return 0

        stmt = select(CardEmbedding.card_id).where(
            CardEmbedding.user_id == user_id,
            CardEmbedding.deck_id.in_(scope),
        )
        rows = (await self.db.execute(stmt)).scalars().all()
        return len(rows)

    # --- KNN --------------------------------------------------------------

    async def knn(
        self,
        user_id: str,
        deck_ids: Sequence[int],
        card_id: int,
        k: Optional[int] = None,
        threshold: Optional[float] = None,
    ) -> List[Tuple[int, float]]:
        """
        Find the K nearest neighbours of a card inside the given scope.

        Only neighbours whose cosine similarity is >= ``threshold`` are kept.
        Returns a list of (card_id, similarity) ordered by descending
        similarity.

        ``deck_ids`` is the scope of the network: the deck that was built plus
        its subdecks. The neighbours are therefore searched among all of them,
        which is what gives a parent deck the relations that cross its
        subdecks.
        """
        k = k or settings.KN_TOP_K
        threshold = settings.KN_SIMILARITY_THRESHOLD if threshold is None else threshold

        if self._is_postgres:
            return await self._knn_pgvector(user_id, deck_ids, card_id, k, threshold)
        return await self._knn_numpy(user_id, deck_ids, card_id, k, threshold)

    async def _knn_pgvector(
        self,
        user_id: str,
        deck_ids: Sequence[int],
        card_id: int,
        k: int,
        threshold: float,
    ) -> List[Tuple[int, float]]:
        # pgvector's "<=>" is cosine distance, so similarity = 1 - distance.
        # A raw statement is used because the vector column is wrapped in a
        # TypeDecorator, which hides pgvector's Python-level operators.
        scope = [int(d) for d in deck_ids]
        if not scope:
            return []

        stmt = text(
            """
            SELECT card_id, 1 - (embedding <=> CAST(:vec AS vector)) AS sim
            FROM card_embeddings
            WHERE user_id = :uid
              AND deck_id = ANY(:scope)
              AND card_id <> :cid
            ORDER BY embedding <=> CAST(:vec AS vector)
            LIMIT :k
            """
        )
        target = await self._get_vector(user_id, card_id)
        if target is None:
            return []
        rows = (
            await self.db.execute(
                stmt,
                {
                    "uid": user_id,
                    "scope": scope,
                    "cid": card_id,
                    "k": k,
                    "vec": vector_to_pg_string(target),
                },
            )
        ).all()
        return [
            (int(row.card_id), float(row.sim))
            for row in rows
            if row.sim is not None and float(row.sim) >= threshold
        ]

    async def _get_vector(
        self, user_id: str, card_id: int
    ) -> Optional[List[float]]:
        """Fetch a single stored vector."""
        stmt = select(CardEmbedding.embedding).where(
            CardEmbedding.user_id == user_id,
            CardEmbedding.card_id == card_id,
        )
        row = (await self.db.execute(stmt)).first()
        if row is None or row[0] is None:
            return None
        return [float(v) for v in row[0]]

    async def _knn_numpy(
        self,
        user_id: str,
        deck_ids: Sequence[int],
        card_id: int,
        k: int,
        threshold: float,
    ) -> List[Tuple[int, float]]:
        scope_ids, matrix = await self.all_embeddings(user_id, deck_ids)
        if not scope_ids:
            return []

        try:
            target_index = scope_ids.index(card_id)
        except ValueError:
            return []

        target = matrix[target_index]
        # Vectors are already normalised -> dot product == cosine similarity.
        sims = matrix @ target
        order = np.argsort(-sims)
        results: List[Tuple[int, float]] = []
        for idx in order:
            if idx == target_index:
                continue
            sim = float(sims[idx])
            if sim < threshold:
                break
            results.append((scope_ids[int(idx)], sim))
            if len(results) >= k:
                break
        return results


def _normalize(matrix: np.ndarray) -> np.ndarray:
    """L2-normalise each row of a matrix (no-op for zero vectors)."""
    if matrix.size == 0:
        return matrix
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return matrix / norms
