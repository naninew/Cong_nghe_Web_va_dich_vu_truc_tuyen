"""
End-to-end verification of the "Cách 2" knowledge-network semantics.

Checks, on the real development database:

1. Building a parent deck keeps the embeddings of its children (the vector
   belongs to the card, not to the network).
2. The parent and the child own two independent networks: each has its own
   edges, stored under its own deck id.
3. The parent network really spans the subdecks (it contains relations that
   cross the parent/child boundary) and building it leaves the child's
   network alone.
4. A deck that was never built shows the empty state instead of a forest of
   isolated nodes.

The check of point 1 runs inside a transaction that is rolled back at the
end, so the development database is left untouched.
"""

import asyncio
import hashlib
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import numpy as np
from sqlalchemy import func, select

from app.db.session import AsyncSessionLocal
from app.models.card import Card
from app.models.deck import Deck
from app.models.knowledge import CardEmbedding, KnowledgeEdge, KnowledgeNetwork
from app.services.deck_service import DeckService
from app.services.kn.embedding import EmbeddingService
from app.services.kn.graph_service import KnowledgeNetworkService
from app.services.kn.vector_store import VectorStore

failures = []


def fake_embedder() -> EmbeddingService:
    """
    Deterministic stand-in for BGE-M3 (see verify_knowledge_network.py).

    Cards are grouped into semantic clusters by hashing their leading token,
    so cards of the same cluster end up close to each other in vector space.
    """
    service = EmbeddingService.instance()
    cluster_count = 12

    def stable_hash(text: str) -> int:
        digest = hashlib.md5(text.encode("utf-8")).hexdigest()
        return int(digest[:8], 16)

    def cluster_of(text: str) -> int:
        head = text.split("|")[0].strip().lower()
        if not head:
            return 0
        return stable_hash(head) % cluster_count

    async def encode_texts(texts):
        vectors = []
        for text in texts:
            cluster = cluster_of(text)
            base = np.zeros(1024, dtype=np.float32)
            base[cluster * 10 : cluster * 10 + 10] = 1.0
            rng = np.random.default_rng(stable_hash(text))
            vec = base + 0.05 * rng.standard_normal(1024).astype(np.float32)
            vec /= np.linalg.norm(vec)
            vectors.append(vec)
        return np.asarray(vectors, dtype=np.float32)

    service.encode_texts = encode_texts  # type: ignore[assignment]
    return service


def check(label: str, ok: bool, detail: str = "") -> None:
    print(f"[{'PASS' if ok else 'FAIL'}] {label}" + (f" - {detail}" if detail else ""))
    if not ok:
        failures.append(label)


async def main() -> int:
    async with AsyncSessionLocal() as db:
        # --- Pick the deck that has already been built -------------------
        built = (
            await db.execute(
                select(Deck, KnowledgeNetwork)
                .join(KnowledgeNetwork, KnowledgeNetwork.deck_id == Deck.id)
                .limit(1)
            )
        ).first()
        if built is None:
            print("No built network in the database. Build one first.")
            return 1

        child, _network = built
        user_id = child.user_id
        child_id = child.id

        # Its parent is the deck whose name is the child's name without the
        # last "::" segment.
        parent_name = child.name.rsplit("::", 1)[0]
        parent = (
            await db.execute(
                select(Deck).where(
                    Deck.user_id == user_id, Deck.name == parent_name
                )
            )
        ).scalars().first()
        if parent is None:
            print(f"No parent deck found for '{child.name}'.")
            return 1
        parent_id = parent.id

        print(f"Child  : {child.name} (#{child_id})")
        print(f"Parent : {parent.name} (#{parent_id})")
        print()

        store = VectorStore(db)
        fake_embedder()

        # --- 1. The vector stays with the card ---------------------------
        child_card = (
            await db.execute(
                select(Card)
                .join(CardEmbedding, CardEmbedding.card_id == Card.id)
                .where(Card.user_id == user_id, Card.deck_id == child_id)
                .limit(1)
            )
        ).scalars().first()

        if child_card is None:
            print("[SKIP] No embedded card found in the child deck.")
        else:
            before = await store.count_for_deck(user_id, [child_id])
            # Simulate the build of the parent: the item carries the card's
            # own deck, so the vector must not move.
            await store.upsert_cards(
                user_id,
                parent_id,
                [
                    {
                        "card_id": child_card.id,
                        "note_id": child_card.note_id,
                        "content_hash": "verify-unchanged",
                        "vector": [0.0] * 1024,
                        "deck_id": child_id,
                    }
                ],
                "verify-model",
            )
            await db.flush()
            after = await store.count_for_deck(user_id, [child_id])
            check(
                "Building the parent keeps the child's embeddings",
                before == after and after > 0,
                f"before={before} after={after}",
            )
            # Undo the simulation.
            await db.rollback()

        # --- 2. The child owns its own edges ----------------------------
        child_edges = (
            await db.execute(
                select(func.count(KnowledgeEdge.id)).where(
                    KnowledgeEdge.user_id == user_id,
                    KnowledgeEdge.deck_id == child_id,
                )
            )
        ).scalar() or 0
        check(
            "The child has its own edges",
            child_edges > 0,
            f"{child_edges} edges on deck {child_id}",
        )

        # --- 3. The parent scope spans the subdecks ---------------------
        parent_scope = await DeckService.get_deck_and_child_ids(
            db, user_id, parent_id
        )
        check(
            "The parent scope contains the child",
            child_id in parent_scope,
            f"{len(parent_scope)} decks in the scope",
        )

        # --- 3b. Build the parent and check it holds cross-deck edges ----
        if len(parent_scope) > 8:
            print("[SKIP] The parent scope is too large to be rebuilt here.")
        else:
            await KnowledgeNetworkService.build_deck_network(
                db, user_id, parent_id, "verify_cach2_parent"
            )
            parent_edges = (
                await db.execute(
                    select(func.count(KnowledgeEdge.id)).where(
                        KnowledgeEdge.user_id == user_id,
                        KnowledgeEdge.deck_id == parent_id,
                    )
                )
            ).scalar() or 0
            # An edge crosses the subdecks when its two cards do not belong
            # to the same deck.
            cross = 0
            inside = 0
            edge_rows = (
                await db.execute(
                    select(
                        KnowledgeEdge.source_card_id,
                        KnowledgeEdge.target_card_id,
                    ).where(
                        KnowledgeEdge.user_id == user_id,
                        KnowledgeEdge.deck_id == parent_id,
                    )
                )
            ).all()
            if edge_rows:
                card_ids = {src for src, _dst in edge_rows} | {
                    dst for _src, dst in edge_rows
                }
                deck_of = dict(
                    (
                        await db.execute(
                            select(Card.id, Card.deck_id).where(Card.id.in_(card_ids))
                        )
                    ).all()
                )
                for src, dst in edge_rows:
                    if deck_of.get(src) != deck_of.get(dst):
                        cross += 1
                    else:
                        inside += 1
            check(
                "The parent network was built with its own edges",
                parent_edges > 0,
                f"{parent_edges} edges on deck {parent_id}",
            )
            check(
                "The parent network holds relations that cross its subdecks",
                cross > 0,
                f"{cross} edges linking two different subdecks, "
                f"{inside} inside a single subdeck",
            )

            # The child's own network must be untouched by the parent's build.
            child_edges_after = (
                await db.execute(
                    select(func.count(KnowledgeEdge.id)).where(
                        KnowledgeEdge.user_id == user_id,
                        KnowledgeEdge.deck_id == child_id,
                    )
                )
            ).scalar() or 0
            check(
                "Building the parent leaves the child's edges alone",
                child_edges_after == child_edges,
                f"{child_edges} -> {child_edges_after}",
            )

            # The parent graph must show the cards of the whole scope.
            parent_graph = await KnowledgeNetworkService.get_graph(
                db, user_id, parent_id
            )
            child_graph = await KnowledgeNetworkService.get_graph(db, user_id, child_id)
            check(
                "The parent graph shows more cards than the child's",
                parent_graph["stats"]["total_nodes"] > child_graph["stats"]["total_nodes"],
                f"parent={parent_graph['stats']['total_nodes']} nodes, "
                f"child={child_graph['stats']['total_nodes']} nodes",
            )

        # --- 4. A deck without network shows the empty state --------------
        orphan = (
            await db.execute(
                select(Deck)
                .where(Deck.user_id == user_id)
                .where(
                    ~select(func.count(KnowledgeNetwork.id))
                    .where(KnowledgeNetwork.deck_id == Deck.id)
                    .exists()
                )
                .limit(1)
            )
        ).scalars().first()

        if orphan is None:
            print("[SKIP] Every deck has a network.")
        else:
            orphan_id = orphan.id
            graph = await KnowledgeNetworkService.get_graph(db, user_id, orphan_id)
            check(
                "A deck without network returns an empty graph",
                graph["stats"]["total_nodes"] == 0 and graph["stats"]["total_edges"] == 0,
                f"deck {orphan_id}: {graph['stats']['total_nodes']} nodes",
            )
            eligibility = await KnowledgeNetworkService.get_eligibility(
                db, user_id, orphan_id
            )
            check(
                "A deck without network is not ready",
                eligibility["is_ready"] is False,
                f"is_ready={eligibility['is_ready']} "
                f"has_network={eligibility['has_network']}",
            )

    print()
    if failures:
        print(f"{len(failures)} check(s) FAILED: {failures}")
        return 1
    print("All Cách 2 checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
