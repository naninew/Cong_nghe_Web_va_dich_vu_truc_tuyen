"""
Knowledge Network API Endpoints.

Exposes the knowledge graph of a deck: building it, polling the build job,
fetching the graph, the analysis and the eligibility check (used to warn the
user about decks that rely on pictures).
"""

import asyncio
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from ...db.session import get_db
from ...models.user import User
from ...core.deps import get_current_user
from ...core.config import settings
from ...models.card import Card
from ...models.deck import Deck
from ...models.knowledge import KnowledgeNetwork
from ...services.deck_service import DeckService
from ...services.kn.embedding import EmbeddingService, EmbeddingUnavailableError
from ...services.kn.graph_service import KnowledgeNetworkService
from sqlalchemy import func
from sqlalchemy.future import select

router = APIRouter(prefix="/knowledge-network", tags=["knowledge-network"])


async def _get_owned_deck(db: AsyncSession, user: User, deck_id: int) -> Deck:
    res = await db.execute(select(Deck).where(Deck.id == deck_id, Deck.user_id == user.id))
    deck = res.scalars().first()
    if not deck:
        raise HTTPException(status_code=404, detail="Deck not found")
    return deck


@router.get("/built-decks")
async def list_built_knowledge_decks(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return built leaf Knowledge Networks for the current user with summary counts."""
    all_deck_names = (
        await db.execute(select(Deck.id, Deck.name).where(Deck.user_id == user.id))
    ).all()
    all_names_list = [row[1] for row in all_deck_names]
    parent_ids = {
        int(did)
        for did, name in all_deck_names
        if any(other.startswith(f"{name}::") for other in all_names_list)
    }

    rows = (
        await db.execute(
            select(KnowledgeNetwork, Deck.name)
            .join(Deck, Deck.id == KnowledgeNetwork.deck_id)
            .where(KnowledgeNetwork.user_id == user.id, Deck.user_id == user.id)
            .order_by(Deck.name.asc())
        )
    ).all()

    networks = []
    deck_ids = []
    for kn, deck_name in rows:
        did = int(kn.deck_id)
        if did in parent_ids:
            continue
        deck_ids.append(did)
        networks.append(
            {
                "deck_id": did,
                "name": deck_name,
                "card_count": int(kn.card_count or 0),
                "edge_count": int(kn.edge_count or 0),
                "model": kn.model,
                "built_at": kn.built_at.isoformat() if kn.built_at else None,
            }
        )

    networks.sort(key=lambda item: (item["edge_count"] == 0, -item["edge_count"], item["name"]))
    return {"deck_ids": deck_ids, "networks": networks}


@router.post("/decks/{deck_id}/build")
async def build_knowledge_network(
    deck_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Start building the knowledge network of a deck.

    The heavy work (embedding + KNN) runs in the background; the returned
    job id is polled through ``GET /knowledge-network/jobs/{job_id}``.
    """
    await _get_owned_deck(db, user, deck_id)

    if not EmbeddingService.instance().is_available():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Mô hình embedding BGE-M3 chưa sẵn sàng. Hãy tải mô hình về "
                "thư mục model cache hoặc kiểm tra kết nối mạng của máy chủ."
            ),
        )

    # Disallow building mixed parent folder decks; only leaf decks should have a network.
    deck_ids = await DeckService.get_deck_and_child_ids(db, user.id, deck_id)
    if len(deck_ids) > 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Bộ thẻ này là thư mục tổng hợp nhiều chuyên mục con (Kanji, Từ vựng, Ngữ pháp...). "
                "Hãy chọn từng bộ thẻ con bên trong để xây dựng Mạng tri thức AI."
            ),
        )

    total_cards = (
        await db.execute(
            select(func.count(Card.id)).where(
                Card.user_id == user.id, Card.deck_id.in_(deck_ids)
            )
        )
    ).scalar() or 0
    if total_cards > settings.KN_MAX_BUILD_CARDS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Bộ thẻ này có {total_cards:,} thẻ, vượt quá giới hạn "
                f"{settings.KN_MAX_BUILD_CARDS:,} thẻ cho một lần xây dựng. "
                "Hãy xây dựng mạng tri thức cho từng bộ thẻ con thay vì cho toàn bộ cây."
            ),
        )

    job_id = await KnowledgeNetworkService.start_build_job(db, user.id, deck_id)

    # Background task: build the graph and update the job registry.
    # It opens its own session so it does not outlive the request session.
    asyncio.create_task(
        KnowledgeNetworkService.build_deck_network_task(user.id, deck_id, job_id)
    )

    return {"job_id": job_id, "status": "pending", "deck_id": deck_id}


@router.get("/jobs/{job_id}")
async def get_build_job_status(
    job_id: str,
    user: User = Depends(get_current_user),
):
    """Poll the progress of a knowledge-network build job."""
    job = await KnowledgeNetworkService.get_job_status_async(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@router.get("/decks/{deck_id}/graph")
async def get_knowledge_graph(
    deck_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return the nodes, edges and clusters of the deck's knowledge graph."""
    await _get_owned_deck(db, user, deck_id)
    return await KnowledgeNetworkService.get_graph(db, user.id, deck_id)


@router.get("/decks/{deck_id}/analysis")
async def get_knowledge_analysis(
    deck_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Analyse the deck's knowledge graph.

    Returns the knowledge clusters, the fragmented (isolated) cards and the
    highly connected cards the user has not mastered yet.
    """
    await _get_owned_deck(db, user, deck_id)
    return await KnowledgeNetworkService.get_analysis(db, user.id, deck_id)


@router.get("/decks/{deck_id}/eligibility")
async def get_knowledge_eligibility(
    deck_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Check whether the deck suits the knowledge network.

    ``has_images`` warns the user that BGE-M3 only understands text, so decks
    whose meaning is carried by pictures are not fully supported.
    """
    await _get_owned_deck(db, user, deck_id)
    return await KnowledgeNetworkService.get_eligibility(db, user.id, deck_id)
