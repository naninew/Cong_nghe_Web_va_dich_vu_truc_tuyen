"""
HTTP smoke test for the Knowledge Network API.

Starts the FastAPI app with the deterministic stand-in embedder, then calls
every knowledge-network endpoint through the real HTTP stack.

Run with:
    python scripts/verify_kn_api.py
"""

import asyncio
import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import numpy as np
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from app.db.session import AsyncSessionLocal, Base, engine
from app.models.deck import Deck
from app.models.user import User
from app.services.kn.embedding import EmbeddingService


def install_fake_embedder():
    """Deterministic cluster-aware embeddings (see verify_knowledge_network.py)."""
    import hashlib

    service = EmbeddingService.instance()
    cluster_count = 12

    def stable_hash(text: str) -> int:
        return int(hashlib.md5(text.encode("utf-8")).hexdigest()[:8], 16)

    def cluster_of(text: str) -> int:
        head = text.split("|")[0].strip().lower()
        return stable_hash(head) % cluster_count if head else 0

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
    # Pretend the model is available so the build endpoint is not blocked.
    service.is_available = lambda: True  # type: ignore[assignment]
    return service


async def main() -> int:
    failures = []

    def check(label: str, condition: bool, detail: str = "") -> None:
        print(f"[{'PASS' if condition else 'FAIL'}] {label}" + (f" - {detail}" if detail else ""))
        if not condition:
            failures.append(label)

    install_fake_embedder()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    from app.main import app

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        login = await client.post(
            "/api/v1/auth/dev-login",
            json={"email": "kn_verify@example.com", "display_name": "KN API Tester"},
        )
        check("Dev login works", login.status_code == 200)
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        async with AsyncSessionLocal() as db:
            user = (await db.execute(select(User).where(User.email == "kn_verify@example.com"))).scalars().first()
            deck = (
                await db.execute(select(Deck).where(Deck.user_id == user.id).limit(1))
            ).scalars().first()

            if deck is None:
                # Seed the account with the sample deck.
                from app.services.import_service import ImportService

                sample = BACKEND_DIR.parent / "Anki_format_datasets" / "Tieng_Nhat_Tong_hop_N1_to_N5.apkg"
                if sample.exists():
                    print(f"Importing {sample.name} ...")
                    await ImportService.process_apkg_import(
                        file_path=str(sample),
                        user_id=user.id,
                        job_id="kn_api_import",
                        db=db,
                    )
                deck = (
                    await db.execute(select(Deck).where(Deck.user_id == user.id).limit(1))
                ).scalars().first()

        if deck is None:
            print("No deck available. Run verify_knowledge_network.py first to seed the database.")
            return 1

        deck_id = deck.id

        # --- Eligibility -------------------------------------------------
        elig = await client.get(
            f"/api/v1/knowledge-network/decks/{deck_id}/eligibility", headers=headers
        )
        check("GET eligibility returns 200", elig.status_code == 200, str(elig.status_code))
        elig_data = elig.json()
        check("Eligibility has the expected keys",
              all(k in elig_data for k in ("has_images", "total_cards", "embedded_cards")))

        # --- Build --------------------------------------------------------
        build = await client.post(
            f"/api/v1/knowledge-network/decks/{deck_id}/build", headers=headers
        )
        check("POST build returns 200", build.status_code == 200, str(build.status_code))
        job_id = build.json().get("job_id")
        check("Build returns a job id", bool(job_id), str(job_id))

        # --- Poll the job ---------------------------------------------------
        final = None
        for _ in range(120):
            job = await client.get(f"/api/v1/knowledge-network/jobs/{job_id}", headers=headers)
            check("GET job returns 200", job.status_code == 200, str(job.status_code))
            final = job.json()
            if final.get("status") in ("completed", "failed"):
                break
            await asyncio.sleep(1)
        check("Build job finished", final is not None and final.get("status") == "completed",
              final.get("stage", "") if final else "")
        check("Build job reports progress",
              final is not None and final.get("progress_percent") == 100)

        # --- Graph ---------------------------------------------------------
        graph_res = await client.get(
            f"/api/v1/knowledge-network/decks/{deck_id}/graph", headers=headers
        )
        check("GET graph returns 200", graph_res.status_code == 200, str(graph_res.status_code))
        graph = graph_res.json()
        check("Graph has nodes and edges",
              graph["stats"]["total_nodes"] > 0 and graph["stats"]["total_edges"] > 0,
              f"{graph['stats']['total_nodes']} nodes / {graph['stats']['total_edges']} edges")
        check("Nodes carry a mastery level",
              all("mastery_level" in n for n in graph["nodes"]))
        check("Edges carry a similarity", all("similarity" in e for e in graph["edges"]))

        # --- Analysis -------------------------------------------------------
        analysis_res = await client.get(
            f"/api/v1/knowledge-network/decks/{deck_id}/analysis", headers=headers
        )
        check("GET analysis returns 200", analysis_res.status_code == 200, str(analysis_res.status_code))
        analysis = analysis_res.json()
        check("Analysis has the three sections",
              all(k in analysis for k in ("clusters", "isolated", "weak_hub")))

        # --- Study queue with mode -------------------------------------------
        srs = await client.get(
            f"/api/v1/study/queue?deck_id={deck_id}", headers=headers
        )
        check("GET study/queue (srs) returns 200", srs.status_code == 200)
        kn = await client.get(
            f"/api/v1/study/queue?deck_id={deck_id}&mode=knowledge", headers=headers
        )
        check("GET study/queue (knowledge) returns 200", kn.status_code == 200)
        check("Both modes return a valid card shape",
              "card" in kn.json() and "remaining_counts" in kn.json())

        # --- Unknown job ------------------------------------------------------
        missing = await client.get("/api/v1/knowledge-network/jobs/does-not-exist", headers=headers)
        check("Unknown job returns 404", missing.status_code == 404, str(missing.status_code))

    print()
    if failures:
        print(f"{len(failures)} check(s) FAILED: {failures}")
        return 1
    print("All knowledge-network API checks passed.")
    return 0


if __name__ == "__main__":
    os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./kn_verify.db")
    sys.exit(asyncio.run(main()))
