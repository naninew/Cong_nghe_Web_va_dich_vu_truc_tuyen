"""
Seed the local dev database with a knowledge network so the UI can be
inspected without downloading the BGE-M3 model.

Uses the deterministic cluster-aware stand-in embedder, then materialises the
edges and clusters exactly like the production build job does.

Run from the repository root with:
    python backend/scripts/seed_kn_dev.py [username_or_email]
"""

import asyncio
import hashlib
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import numpy as np
from sqlalchemy import delete, func, or_, select

from app.db.session import AsyncSessionLocal, Base, engine
from app.models.deck import Deck
from app.models.knowledge import CardEmbedding, KnowledgeEdge
from app.models.user import User
from app.services.kn.embedding import EmbeddingService
from app.services.kn.graph_service import KnowledgeNetworkService

CLUSTERS = 12


def stable_hash(text: str) -> int:
    return int(hashlib.md5(text.encode("utf-8")).hexdigest()[:8], 16)


def cluster_of(text: str) -> int:
    head = text.split("|")[0].strip().lower()
    return stable_hash(head) % CLUSTERS if head else 0


def install_fake_embedder():
    service = EmbeddingService.instance()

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
    service.is_available = lambda: True  # type: ignore[assignment]
    return service


async def main() -> int:
    identifier = sys.argv[1].strip() if len(sys.argv) > 1 else "demo@gmail.com"
    normalized = identifier.lower()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    install_fake_embedder()

    async with AsyncSessionLocal() as db:
        user = (
            await db.execute(
                select(User).where(
                    or_(
                        func.lower(User.email) == normalized,
                        func.lower(User.username) == normalized,
                    )
                )
            )
        ).scalars().first()
        if user is None:
            print(
                f"[ERROR] User '{identifier}' not found. "
                "Run 'python backend/scripts/seed_users.py' or register an account first."
            )
            return 1

        deck = (
            await db.execute(select(Deck).where(Deck.user_id == user.id).limit(1))
        ).scalars().first()
        if deck is None:
            print(
                f"[ERROR] No deck found for user '{user.username or user.email}'. "
                "Import an .apkg deck first before seeding the knowledge network."
            )
            return 1

        await db.execute(delete(KnowledgeEdge).where(KnowledgeEdge.user_id == user.id))
        await db.execute(delete(CardEmbedding).where(CardEmbedding.user_id == user.id))
        await db.commit()

        job_id = "kn_seed"
        await KnowledgeNetworkService.start_build_job(db, user.id, deck.id)
        await KnowledgeNetworkService.build_deck_network(db, user.id, deck.id, job_id)

        job = KnowledgeNetworkService.get_job_status(job_id)
        graph = await KnowledgeNetworkService.get_graph(db, user.id, deck.id)
        print(f"User      : {user.username} ({user.email})")
        print(f"Deck      : {deck.name} (id={deck.id})")
        print(f"Status    : {job['status']} - {job['stage']}")
        print(f"Nodes     : {graph['stats']['total_nodes']}")
        print(f"Edges     : {graph['stats']['total_edges']}")
        print(f"Clusters  : {graph['stats']['total_clusters']}")
        print(f"\nOpen the network page: http://127.0.0.1:5173/decks/{deck.id}/network")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))