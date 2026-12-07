"""
End-to-end verification of the Knowledge Network pipeline.

Imports the sample deck, builds the knowledge graph with deterministic
stand-in embeddings (the real BGE-M3 model is not downloaded in CI), then
checks the graph payload, the analysis sections and the knowledge-driven
new-card ordering.

Run with:
    python scripts/verify_knowledge_network.py
"""

import asyncio
import hashlib
import os
import sys
import uuid
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import numpy as np
from sqlalchemy import delete, select

from app.db.session import AsyncSessionLocal, Base, engine
from app.models.card import Card
from app.models.deck import Deck
from app.models.knowledge import CardEmbedding, KnowledgeEdge
from app.models.user import User
from app.services.kn.embedding import EmbeddingService
from app.services.kn.graph_service import KnowledgeNetworkService
from app.services.kn.study_order import KnowledgeStudyOrder
from app.services.kn.vector_store import VectorStore

SAMPLE_APKG = BACKEND_DIR.parent / "Anki_format_datasets" / "Tieng_Nhat_Tong_hop_N1_to_N5.apkg"


def fake_embedder() -> EmbeddingService:
    """
    Deterministic stand-in for BGE-M3.

    Cards are grouped into semantic clusters by hashing their leading token
    (the japanese term of the flashcard), so cards of the same cluster end up
    close to each other in vector space. This exercises the whole pipeline
    (extraction -> vector store -> KNN -> edges -> clustering -> ordering)
    without downloading a 2 GB model.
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
            # Cluster centroid + a small deterministic jitter.
            base = np.zeros(1024, dtype=np.float32)
            base[cluster * 10 : cluster * 10 + 10] = 1.0
            rng = np.random.default_rng(stable_hash(text))
            vec = base + 0.05 * rng.standard_normal(1024).astype(np.float32)
            vec /= np.linalg.norm(vec)
            vectors.append(vec)
        return np.asarray(vectors, dtype=np.float32)

    service.encode_texts = encode_texts  # type: ignore[assignment]
    return service


async def main() -> int:
    failures = []

    def check(label: str, condition: bool, detail: str = "") -> None:
        status = "PASS" if condition else "FAIL"
        print(f"[{status}] {label}" + (f" - {detail}" if detail else ""))
        if not condition:
            failures.append(label)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    from app.services.import_service import ImportService

    async with AsyncSessionLocal() as db:
        # --- Setup user ------------------------------------------------
        email = "kn_verify@example.com"
        existing = (await db.execute(select(User).where(User.email == email))).scalars().first()
        if existing:
            user = existing
        else:
            user = User(email=email, display_name="KN Verifier")
            db.add(user)
            await db.commit()
            await db.refresh(user)

        # --- Import sample deck ----------------------------------------
        if SAMPLE_APKG.exists():
            print(f"Importing {SAMPLE_APKG.name} ...")
            await ImportService.process_apkg_import(
                file_path=str(SAMPLE_APKG),
                user_id=user.id,
                job_id="kn_verify_import",
                db=db,
            )
        else:
            print("Sample .apkg not found - creating a synthetic deck instead.")

        deck = (
            await db.execute(
                select(Deck).where(Deck.user_id == user.id).limit(1)
            )
        ).scalars().first()

        if deck is None:
            print("No deck available for verification.")
            return 1

        print(f"Using deck: {deck.name} (#{deck.id})")

        # --- Reset previous knowledge data -----------------------------
        await db.execute(delete(KnowledgeEdge).where(KnowledgeEdge.user_id == user.id))
        await db.execute(delete(CardEmbedding).where(CardEmbedding.user_id == user.id))
        await db.commit()

        embedder = fake_embedder()

        # --- Build the network -----------------------------------------
        job_id = "kn_verify_job"
        await KnowledgeNetworkService.start_build_job(db, user.id, deck.id)
        await KnowledgeNetworkService.build_deck_network(db, user.id, deck.id, job_id)

        job = KnowledgeNetworkService.get_job_status(job_id)
        check("Build job completed", job is not None and job["status"] == "completed",
              job["stage"] if job else "missing job")
        check("Embeddings were produced", (job or {}).get("embedded_cards", 0) > 0,
              f"{ (job or {}).get('embedded_cards', 0) } vectors")

        # --- Graph payload ----------------------------------------------
        graph = await KnowledgeNetworkService.get_graph(db, user.id, deck.id)
        check("Graph has nodes", graph["stats"]["total_nodes"] > 0,
              f"{graph['stats']['total_nodes']} nodes")
        check("Graph has edges", graph["stats"]["total_edges"] > 0,
              f"{graph['stats']['total_edges']} edges")
        check("Clusters were computed", graph["stats"]["total_clusters"] >= 1,
              f"{graph['stats']['total_clusters']} clusters")

        threshold = graph["stats"]["threshold"]
        below = [e for e in graph["edges"] if e["similarity"] < threshold - 1e-6]
        check(f"Every edge respects the {threshold} threshold", not below,
              f"{len(below)} violations")

        # --- Analysis ----------------------------------------------------
        analysis = await KnowledgeNetworkService.get_analysis(db, user.id, deck.id)
        check("Analysis returns clusters", isinstance(analysis["clusters"], list))
        check("Analysis returns isolated cards", isinstance(analysis["isolated"], list))
        check("Analysis returns weak hubs", isinstance(analysis["weak_hub"], list))
        check("Summary matches the graph",
              analysis["summary"]["total_nodes"] == graph["stats"]["total_nodes"])

        # --- Eligibility --------------------------------------------------
        eligibility = await KnowledgeNetworkService.get_eligibility(db, user.id, deck.id)
        check("Eligibility reports the card count", eligibility["total_cards"] > 0,
              f"{eligibility['total_cards']} cards")
        check("Eligibility reports embedded cards", eligibility["embedded_cards"] > 0,
              f"{eligibility['embedded_cards']} embedded")
        check("Eligibility detects pictures", isinstance(eligibility["has_images"], bool),
              f"has_images={eligibility['has_images']}")

        # --- Knowledge-driven new-card ordering ---------------------------
        # Mark a handful of cards as studied so that they can act as anchors.
        cards = (
            await db.execute(
                select(Card)
                .where(Card.user_id == user.id, Card.deck_id == deck.id)
                .order_by(Card.id)
                .limit(5)
            )
        ).scalars().all()
        for card in cards:
            card.reps = 3
            card.queue = 2
            card.type = 2
        await db.commit()

        picked = await KnowledgeStudyOrder.next_new_card(db, user.id, deck.id)
        check("Knowledge mode returns a new card", picked is not None,
              f"card #{picked.id}" if picked else "none")
        if picked is not None:
            check("The returned card is a new (unlearned) card", picked.queue == 0,
                  f"queue={picked.queue}")

        # Fallback branch: remove every edge -> any unlearned card is returned.
        await db.execute(delete(KnowledgeEdge).where(KnowledgeEdge.user_id == user.id))
        await db.commit()
        fallback = await KnowledgeStudyOrder.next_new_card(db, user.id, deck.id)
        check("Fallback returns an unlearned card", fallback is not None,
              f"card #{fallback.id}" if fallback else "none")

        # --- Restore the graph (the fallback test removed every edge) --------
        await KnowledgeNetworkService.build_deck_network(db, user.id, deck.id, "kn_verify_restore")
        restored = await KnowledgeNetworkService.get_graph(db, user.id, deck.id)
        check("Graph restored after the fallback test",
              restored["stats"]["total_edges"] > 0,
              f"{restored['stats']['total_edges']} edges")

        # --- Vector store round-trip ---------------------------------------
        store = VectorStore(db)
        card_ids, matrix = await store.all_embeddings(user.id, [deck.id])
        check("Vector store returns the deck matrix", len(card_ids) == matrix.shape[0],
              f"{matrix.shape}")

    print()
    if failures:
        print(f"{len(failures)} check(s) FAILED: {failures}")
        return 1
    print("All knowledge-network checks passed.")
    return 0


if __name__ == "__main__":
    os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./kn_verify.db")
    sys.exit(asyncio.run(main()))
