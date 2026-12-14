"""
Knowledge Graph Service.

Builds the knowledge network of a deck:

1. Extract the readable text of every flashcard.
2. Embed it with BGE-M3 and store the vector.
3. Run a KNN search per card and keep the neighbours whose cosine similarity
   is above the configured threshold.
4. Group the resulting edges into knowledge clusters (connected components).

It also exposes the analysis used by the UI: knowledge clusters, isolated
(fragmented) knowledge and highly connected cards the user has not mastered.
"""

import re
import uuid
from datetime import datetime
from difflib import SequenceMatcher
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from sqlalchemy import String, delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ...core.config import settings
from ...core.cache import cache_store

_KN_JOB_PREFIX = "memora:kn_job:"
_KN_JOB_TTL = 3600
from ...models.card import Card, Note
from ...models.deck import Deck
from ...models.knowledge import CardEmbedding, KnowledgeEdge, KnowledgeNetwork
from ...models.notetype import Notetype
from ...services.deck_service import DeckService
from ..study_service import StudyService
from .embedding import EmbeddingService, EmbeddingUnavailableError, clean_text, content_hash
from .vector_store import VectorStore


# In-memory registry of running build jobs: job_id -> job state
build_jobs: Dict[str, Dict[str, Any]] = {}


# Mastery levels, ordered from weakest to strongest.
MASTERY_LEVELS = ("new", "learning", "weak", "strong", "mastered")


def mastery_level_of(card: Card) -> str:
    """
    Map the SRS state of a card to a mastery level used to colour the graph.

    The thresholds mirror the memory tiers shown on the deck statistics page.
    """
    queue = card.queue
    if queue == 0:
        return "new"
    if queue in (1, 3):
        return "learning"
    ivl = card.ivl or 0
    lapses = card.lapses or 0
    if lapses >= 3:
        return "weak"
    if ivl >= 21:
        return "mastered"
    if ivl >= 8:
        return "strong"
    return "weak"


def _short_label(text: str, limit: int = 48) -> str:
    """Compact label for a graph node."""
    clean = clean_text(text or "")
    if len(clean) <= limit:
        return clean
    return clean[: limit - 1].rstrip() + "…"


_KANJI_RE = re.compile(r"[\u4e00-\u9fff]")
_PUNCT_STRIP_RE = re.compile(r"[〜~…・\.\s\(\)（）\[\]「」『』/／,、。?!？！\-_=+=>]+")


def _normalize_target_term(card: Card) -> str:
    """Extract clean target expression/Kanji (before any '=>' translation) for lexical comparison."""
    note = card.note
    if not note or not note.fields:
        return ""
    fields = note.fields or []
    notetype = note.notetype
    field_names = (
        [f.name for f in sorted(notetype.fields, key=lambda x: x.ord)]
        if notetype and notetype.fields
        else []
    )
    field_map: Dict[str, str] = {}
    for idx, name in enumerate(field_names):
        field_map[name.lower()] = fields[idx] if idx < len(fields) else ""

    raw_term = ""
    for key in ("expression", "kanji", "grammartitle", "front", "word", "vocabulary", "term", "từ", "question"):
        if field_map.get(key):
            raw_term = field_map[key]
            break
    if not raw_term:
        raw_term = fields[0]

    cleaned = clean_text(raw_term)
    if "=>" in cleaned:
        cleaned = cleaned.split("=>", 1)[0].strip()
    return _PUNCT_STRIP_RE.sub("", cleaned).lower()


def _lexical_term_similarity(term_a: str, term_b: str) -> float:
    """
    Score character/Kanji similarity in [0.0, 1.0] so cards sharing Kanji or
    morphological stems rank higher and get learned together.
    """
    if not term_a or not term_b:
        return 0.0
    if term_a == term_b:
        return 1.0

    seq_ratio = SequenceMatcher(None, term_a, term_b).ratio()
    kanji_a = set(_KANJI_RE.findall(term_a))
    kanji_b = set(_KANJI_RE.findall(term_b))
    if kanji_a and kanji_b:
        kanji_jaccard = len(kanji_a & kanji_b) / len(kanji_a | kanji_b)
        return min(1.0, 0.55 * kanji_jaccard + 0.45 * seq_ratio)
    return min(1.0, seq_ratio)


class KnowledgeNetworkService:
    """
    All knowledge-network operations for a single deck.
    """

    # ------------------------------------------------------------------
    # Build job
    # ------------------------------------------------------------------

    @staticmethod
    def get_job_status(job_id: str) -> Optional[Dict[str, Any]]:
        return build_jobs.get(job_id)

    @staticmethod
    async def get_job_status_async(job_id: str) -> Optional[Dict[str, Any]]:
        job = build_jobs.get(job_id)
        if job is not None:
            return job
        return await cache_store.get_json(f"{_KN_JOB_PREFIX}{job_id}")

    @staticmethod
    async def _sync_job(job_id: str) -> None:
        job = build_jobs.get(job_id)
        if job is not None:
            await cache_store.set_json(f"{_KN_JOB_PREFIX}{job_id}", job, ttl_seconds=_KN_JOB_TTL)

    @staticmethod
    async def start_build_job(db: AsyncSession, user_id: str, deck_id: int) -> str:
        """
        Register a new build job and return its id.

        The heavy work runs in a background task so the HTTP request returns
        immediately; progress is polled through ``/jobs/{job_id}``.
        """
        job_id = str(uuid.uuid4())
        build_jobs[job_id] = {
            "job_id": job_id,
            "status": "pending",
            "progress_percent": 0,
            "stage": "Đang chuẩn bị...",
            "total_cards": 0,
            "processed_cards": 0,
            "embedded_cards": 0,
            "edges_created": 0,
            "error_message": None,
            "created_at": datetime.utcnow().isoformat(),
        }
        await KnowledgeNetworkService._sync_job(job_id)
        return job_id

    @staticmethod
    async def build_deck_network_task(user_id: str, deck_id: int, job_id: str) -> None:
        """
        Background wrapper around :meth:`build_deck_network`.

        Opens its own database session so the build is not bound to the
        lifetime of the HTTP request that started it.
        """
        from ...db.session import AsyncSessionLocal

        try:
            async with AsyncSessionLocal() as db:
                await KnowledgeNetworkService.build_deck_network(
                    db, user_id, deck_id, job_id
                )
        except Exception as exc:  # pragma: no cover - defensive
            job = build_jobs.get(job_id)
            if job:
                job.update({"status": "failed", "error_message": str(exc), "stage": "Lỗi không xác định"})
                await KnowledgeNetworkService._sync_job(job_id)

    @staticmethod
    async def build_deck_network(db: AsyncSession, user_id: str, deck_id: int, job_id: str) -> None:
        """
        Build the knowledge network of a deck.

        Runs as a background task and updates the job registry as it goes.
        """
        job = build_jobs.setdefault(job_id, {"job_id": job_id, "status": "pending"})
        try:
            job.update({"status": "processing", "progress_percent": 2, "stage": "Đang thu thập thẻ..."})
            await KnowledgeNetworkService._sync_job(job_id)

            deck_ids = await DeckService.get_deck_and_child_ids(db, user_id, deck_id)

            stmt = (
                select(Card)
                .options(
                    selectinload(Card.note).selectinload(Note.notetype).selectinload(Notetype.fields),
                )
                .where(Card.user_id == user_id, Card.deck_id.in_(deck_ids))
                .order_by(Card.id)
            )
            cards = (await db.execute(stmt)).scalars().all()
            total = len(cards)
            job["total_cards"] = total
            if total == 0:
                job.update({"status": "completed", "progress_percent": 100, "stage": "Bộ thẻ rỗng"})
                await KnowledgeNetworkService._sync_job(job_id)
                return

            # --- 1. Extract text -----------------------------------------
            job.update({"progress_percent": 5, "stage": "Đang trích xuất nội dung thẻ..."})
            await KnowledgeNetworkService._sync_job(job_id)
            texts: List[str] = []
            card_ids: List[int] = []
            note_ids: List[int] = []
            hashes: List[str] = []
            card_deck_ids: List[int] = []
            for card in cards:
                text = await KnowledgeNetworkService._card_text(card)
                texts.append(text)
                card_ids.append(card.id)
                note_ids.append(card.note_id)
                hashes.append(content_hash(text))
                # The vector belongs to the card, not to the network: it is
                # stored under the card's own deck so that building a parent
                # deck does not steal the embeddings of its children.
                card_deck_ids.append(card.deck_id)

            # --- 2. Embed -------------------------------------------------
            job.update({"progress_percent": 15, "stage": "Đang phân tích nội dung thẻ..."})
            await KnowledgeNetworkService._sync_job(job_id)
            embedder = EmbeddingService.instance()
            vectors = await embedder.encode_texts(texts)
            job["embedded_cards"] = int(vectors.shape[0]) if vectors.size else 0

            store = VectorStore(db)
            items = [
                {
                    "card_id": card_ids[i],
                    "note_id": note_ids[i],
                    "content_hash": hashes[i],
                    "vector": vectors[i].tolist(),
                    "deck_id": card_deck_ids[i],
                }
                for i in range(len(card_ids))
            ]
            written = await store.upsert_cards(user_id, deck_id, items, embedder.model_name)
            job.update({"progress_percent": 55, "stage": "Đang kết nối các thẻ liên quan..."})
            await KnowledgeNetworkService._sync_job(job_id)

            # --- 3. Build hybrid weighted edges --------------------------
            job.update({"progress_percent": 60, "stage": "Đang tính liên kết ngữ nghĩa & mặt chữ..."})
            await KnowledgeNetworkService._sync_job(job_id)

            term_by_id: Dict[int, str] = {c.id: _normalize_target_term(c) for c in cards}
            edges, cluster_count = await KnowledgeNetworkService._compute_hybrid_edges_and_persist(
                db=db,
                store=store,
                user_id=user_id,
                deck_id=deck_id,
                deck_ids=deck_ids,
                card_ids=card_ids,
                term_by_id=term_by_id,
                model_name=embedder.model_name,
                job_id=job_id,
            )
            job["edges_created"] = len(edges)
            job.update({"progress_percent": 96, "stage": f"Đã tạo {len(edges)} liên kết ({cluster_count} cụm)"})
            await KnowledgeNetworkService._sync_job(job_id)

            job.update({"status": "completed", "progress_percent": 100, "stage": "Hoàn tất"})
            await KnowledgeNetworkService._sync_job(job_id)
        except EmbeddingUnavailableError as exc:
            job.update({"status": "failed", "error_message": str(exc), "stage": "Lỗi mô hình embedding"})
            await KnowledgeNetworkService._sync_job(job_id)
        except Exception as exc:  # pragma: no cover - defensive
            job.update({"status": "failed", "error_message": str(exc), "stage": "Lỗi không xác định"})
            await KnowledgeNetworkService._sync_job(job_id)

    @staticmethod
    async def _compute_hybrid_edges_and_persist(
        db: AsyncSession,
        store: VectorStore,
        user_id: str,
        deck_id: int,
        deck_ids: List[int],
        card_ids: List[int],
        term_by_id: Dict[int, str],
        model_name: str,
        job_id: Optional[str] = None,
    ) -> Tuple[List[Tuple[int, int, float]], int]:
        """Compute hybrid weighted edges from stored embeddings and persist KnowledgeEdge + marker."""
        await db.execute(
            delete(KnowledgeEdge).where(
                KnowledgeEdge.user_id == user_id,
                KnowledgeEdge.deck_id == deck_id,
            )
        )
        await db.commit()

        edges: List[Tuple[int, int, float]] = []
        seen_pairs: Set[Tuple[int, int]] = set()
        threshold = settings.KN_SIMILARITY_THRESHOLD
        top_k = settings.KN_TOP_K
        w_sem = settings.KN_SEMANTIC_WEIGHT
        w_lex = settings.KN_LEXICAL_WEIGHT
        candidate_floor = max(0.54, threshold - 0.10)
        total = len(card_ids)
        job = build_jobs.get(job_id) if job_id else None

        for index, source_id in enumerate(card_ids):
            neighbours = await store.knn(
                user_id,
                deck_ids,
                source_id,
                k=top_k * 2,
                threshold=candidate_floor,
            )
            src_term = term_by_id.get(source_id, "")
            scored: List[Tuple[int, float]] = []
            for target_id, sem_sim in neighbours:
                if target_id == source_id:
                    continue
                lex_sim = _lexical_term_similarity(src_term, term_by_id.get(target_id, ""))
                hybrid = min(1.0, round(w_sem * float(sem_sim) + w_lex * lex_sim, 4))
                if hybrid >= threshold:
                    scored.append((target_id, hybrid))

            scored.sort(key=lambda x: x[1], reverse=True)
            for target_id, sim in scored[:top_k]:
                key = (min(source_id, target_id), max(source_id, target_id))
                if key in seen_pairs:
                    continue
                seen_pairs.add(key)
                edges.append((source_id, target_id, float(sim)))

            if job is not None:
                job["processed_cards"] = index + 1
                if total > 0 and (index + 1) % 10 == 0:
                    job["progress_percent"] = 60 + int((index + 1) / total * 30)
                    await KnowledgeNetworkService._sync_job(job_id)

        db.add_all(
            [
                KnowledgeEdge(
                    user_id=user_id,
                    deck_id=deck_id,
                    source_card_id=src,
                    target_card_id=dst,
                    similarity=sim,
                )
                for src, dst, sim in edges
            ]
        )
        existing_network = (
            await db.execute(
                select(KnowledgeNetwork).where(
                    KnowledgeNetwork.user_id == user_id,
                    KnowledgeNetwork.deck_id == deck_id,
                )
            )
        ).scalars().first()
        if existing_network is None:
            db.add(
                KnowledgeNetwork(
                    user_id=user_id,
                    deck_id=deck_id,
                    model=model_name,
                    card_count=len(card_ids),
                    edge_count=len(edges),
                )
            )
        else:
            existing_network.model = model_name
            existing_network.card_count = len(card_ids)
            existing_network.edge_count = len(edges)
            existing_network.built_at = datetime.utcnow()
        await db.commit()

        clusters = KnowledgeNetworkService.compute_clusters(card_ids, edges)
        cluster_count = len(set(clusters.values())) if clusters else 0
        build_jobs.setdefault("__last_cluster_count__", {})[f"{user_id}:{deck_id}"] = cluster_count
        return edges, cluster_count

    @staticmethod
    async def rebuild_edges_for_deck(db: AsyncSession, user_id: str, deck_id: int) -> Tuple[int, int]:
        """Recompute hybrid weighted edges immediately using already-stored embeddings."""
        deck_ids = await DeckService.get_deck_and_child_ids(db, user_id, deck_id)
        cards = (
            await db.execute(
                select(Card)
                .options(selectinload(Card.note).selectinload(Note.notetype).selectinload(Notetype.fields))
                .where(Card.user_id == user_id, Card.deck_id.in_(deck_ids))
                .order_by(Card.id)
            )
        ).scalars().all()
        card_ids = [c.id for c in cards]
        term_by_id = {c.id: _normalize_target_term(c) for c in cards}
        store = VectorStore(db)
        edges, cluster_count = await KnowledgeNetworkService._compute_hybrid_edges_and_persist(
            db=db,
            store=store,
            user_id=user_id,
            deck_id=deck_id,
            deck_ids=deck_ids,
            card_ids=card_ids,
            term_by_id=term_by_id,
            model_name=settings.EMBEDDING_MODEL_NAME,
        )
        return len(edges), cluster_count

    @staticmethod
    async def _card_text(card: Card) -> str:
        """
        Build the semantic text of a card from its note fields.

        Reuses the cleaning logic of the study service so that HTML, audio and
        image references never reach the embedding model.
        """
        note = card.note
        if not note:
            return ""

        fields = note.fields or []
        notetype = note.notetype
        field_names = (
            [f.name for f in sorted(notetype.fields, key=lambda x: x.ord)]
            if notetype and notetype.fields
            else []
        )
        field_map: Dict[str, str] = {}
        for idx, name in enumerate(field_names):
            field_map[name.lower()] = fields[idx] if idx < len(fields) else ""

        def pick(*keys: str) -> str:
            for key in keys:
                if field_map.get(key):
                    return field_map[key]
            return ""

        # Strip any leftover [sound:...] or HTML and pick meaningful label for any deck schema
        term = pick(
            "expression", "kanji", "grammartitle", "front", "question", "câu hỏi",
            "word", "vocabulary", "term", "từ"
        )
        if not term and fields:
            for raw_f in fields:
                if clean_text(raw_f):
                    term = raw_f
                    break

        meaning = pick(
            "meaning", "usage", "back", "answer", "đáp án đúng", "definition",
            "vietnamese", "nghĩa", "nghia"
        )
        if not meaning and len(fields) > 2:
            meaning = fields[2]
        elif not meaning and len(fields) > 1:
            meaning = fields[1]

        # Embed core concept (term + meaning) without noisy long example sentences
        return EmbeddingService.build_card_text(term, meaning)

    @staticmethod
    async def _persist_clusters(
        db: AsyncSession,
        user_id: str,
        deck_id: int,
        card_ids: Sequence[int],
        edges: Sequence[Tuple[int, int, float]],
    ) -> Dict[int, int]:
        """
        Compute the connected components of the graph.

        The mapping itself is not persisted (it is cheap to recompute from the
        edge list), but the number of clusters is reported through the job
        registry so the UI can show it.
        """
        clusters = KnowledgeNetworkService.compute_clusters(card_ids, edges)
        cluster_count = len(set(clusters.values())) if clusters else 0
        build_jobs.setdefault("__last_cluster_count__", {})[f"{user_id}:{deck_id}"] = cluster_count
        return clusters

    # ------------------------------------------------------------------
    # Clustering
    # ------------------------------------------------------------------

    @staticmethod
    def compute_clusters(
        card_ids: Sequence[int],
        edges: Sequence[Tuple[int, int, float]],
    ) -> Dict[int, int]:
        """
        Group cards into semantic communities using weighted Label Propagation.

        Unlike raw connected_components (which merges an entire dense deck into
        a single giant hairball), weighted label propagation separates dense
        semantic neighbourhoods into distinct topic clusters while keeping isolated
        cards in their own singletons.
        """
        if not card_ids:
            return {}

        # Build symmetric weighted adjacency list
        adj: Dict[int, List[Tuple[int, float]]] = {cid: [] for cid in card_ids}
        for src, dst, sim in edges:
            if src == dst or src not in adj or dst not in adj:
                continue
            w = max(0.01, float(sim))
            adj[src].append((dst, w))
            adj[dst].append((src, w))

        # Deterministic weighted label propagation (converges fast on <= 5000 nodes)
        labels: Dict[int, int] = {cid: cid for cid in card_ids}
        ordered = sorted(card_ids)

        for _ in range(15):
            changed = 0
            for u in ordered:
                nbrs = adj[u]
                if not nbrs:
                    continue
                scores: Dict[int, float] = {}
                for v, w in nbrs:
                    lbl = labels[v]
                    scores[lbl] = scores.get(lbl, 0.0) + w
                # Deterministic tie-breaking by highest score then smallest label id
                best_lbl = max(scores.items(), key=lambda kv: (round(kv[1], 6), -kv[0]))[0]
                if best_lbl != labels[u]:
                    labels[u] = best_lbl
                    changed += 1
            if changed == 0:
                break

        # Split giant super-clusters (> max_cluster_size) using similarity-seeded
        # greedy expansion so each topic cluster stays focused and readable.
        max_cluster_size = 18
        grouped: Dict[int, List[int]] = {}
        for cid in ordered:
            grouped.setdefault(labels[cid], []).append(cid)

        final_groups: List[List[int]] = []
        for lbl in sorted(grouped.keys()):
            members = grouped[lbl]
            if len(members) <= max_cluster_size:
                final_groups.append(members)
                continue

            member_set = set(members)
            weighted_deg: Dict[int, float] = {m: 0.0 for m in members}
            internal_nbrs: Dict[int, List[Tuple[int, float]]] = {m: [] for m in members}
            for u in members:
                for v, w in adj[u]:
                    if v in member_set:
                        internal_nbrs[u].append((v, w))
                        weighted_deg[u] += w

            unassigned = set(members)
            while unassigned:
                seed = max(unassigned, key=lambda m: (round(weighted_deg[m], 6), -m))
                chunk = [seed]
                unassigned.remove(seed)

                affinity: Dict[int, float] = {}
                for v, w in internal_nbrs[seed]:
                    if v in unassigned:
                        affinity[v] = affinity.get(v, 0.0) + w

                while len(chunk) < max_cluster_size and unassigned and affinity:
                    nxt = max(
                        affinity.items(),
                        key=lambda kv: (round(kv[1], 6), -kv[0]),
                    )[0]
                    affinity.pop(nxt, None)
                    if nxt not in unassigned:
                        continue
                    chunk.append(nxt)
                    unassigned.remove(nxt)
                    for v, w in internal_nbrs[nxt]:
                        if v in unassigned:
                            affinity[v] = affinity.get(v, 0.0) + w

                final_groups.append(chunk)

        final_groups.sort(key=lambda grp: min(grp))
        cluster_by_card: Dict[int, int] = {}
        for idx, grp in enumerate(final_groups):
            for cid in grp:
                cluster_by_card[cid] = idx
        return cluster_by_card

    @staticmethod
    def _union_find_clusters(
        card_ids: Sequence[int],
        edges: Sequence[Tuple[int, int, float]],
    ) -> Dict[int, int]:
        """Union-find fallback used when scipy is unavailable."""
        parent = {cid: cid for cid in card_ids}

        def find(x: int) -> int:
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        def union(a: int, b: int) -> None:
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[rb] = ra

        for src, dst, _sim in edges:
            if src in parent and dst in parent:
                union(src, dst)

        roots = sorted({find(cid) for cid in card_ids})
        root_index = {root: i for i, root in enumerate(roots)}
        return {cid: root_index[find(cid)] for cid in card_ids}

    # ------------------------------------------------------------------
    # Graph payload
    # ------------------------------------------------------------------

    @staticmethod
    async def _load_network(
        db: AsyncSession,
        user_id: str,
        deck_id: int,
    ) -> Optional[Tuple[Dict[int, Card], List[Tuple[int, int, float]]]]:
        """
        Load the raw material of a deck's knowledge network.

        Returns ``(card_by_id, edge_tuples)`` or ``None`` when the deck has no
        network yet - i.e. nothing has ever been embedded for it.

        The early exit matters: a deck tree can hold tens of thousands of
        cards, and rendering them as isolated nodes would both flood the
        browser and freeze Cytoscape's layout. A deck that has not been built
        must simply show the empty state.

        Scope: every network owns its own edges, stored under the exact
        ``deck_id`` it was built for. A parent deck therefore has its own
        network - built by a KNN pass over the whole tree, including the
        relations that cross its subdecks - and must not borrow the edges of
        its children, which were computed on a smaller scope.
        """
        deck_ids = await DeckService.get_deck_and_child_ids(db, user_id, deck_id)

        # A network exists only if it has been built for THIS deck. The
        # marker is stored separately from the edges so that a deck with a
        # single card (and therefore no neighbour at all) still counts as
        # built.
        network = (
            await db.execute(
                select(KnowledgeNetwork).where(
                    KnowledgeNetwork.user_id == user_id,
                    KnowledgeNetwork.deck_id == deck_id,
                )
            )
        ).scalars().first()
        if network is None:
            return None

        # The nodes are the cards of the scope (the deck and its subdecks)
        # that have a semantic vector.
        embedded_ids = select(CardEmbedding.card_id).where(
            CardEmbedding.user_id == user_id,
            CardEmbedding.deck_id.in_(deck_ids),
        )
        card_stmt = (
            select(Card)
            .options(selectinload(Card.note))
            .where(
                Card.user_id == user_id,
                Card.deck_id.in_(deck_ids),
                Card.id.in_(embedded_ids),
            )
            .order_by(Card.id)
        )
        cards = (await db.execute(card_stmt)).scalars().all()
        card_by_id = {c.id: c for c in cards}

        edge_stmt = select(KnowledgeEdge).where(
            KnowledgeEdge.user_id == user_id,
            KnowledgeEdge.deck_id == deck_id,
        )
        edges_rows = (await db.execute(edge_stmt)).scalars().all()
        edge_tuples = [
            (e.source_card_id, e.target_card_id, e.similarity)
            for e in edges_rows
            if e.source_card_id in card_by_id and e.target_card_id in card_by_id
        ]
        return card_by_id, edge_tuples

    @staticmethod
    def _build_nodes(
        card_by_id: Dict[int, Card],
        edge_tuples: Sequence[Tuple[int, int, float]],
    ) -> Tuple[List[Dict[str, Any]], Dict[int, int], Dict[int, int]]:
        """
        Turn the raw cards and edges into node payloads.

        Returns ``(nodes, cluster_map, degree)``.
        """
        card_ids = list(card_by_id.keys())
        cluster_map = KnowledgeNetworkService.compute_clusters(card_ids, edge_tuples)

        degree: Dict[int, int] = {cid: 0 for cid in card_ids}
        for src, _dst, _sim in edge_tuples:
            degree[src] = degree.get(src, 0) + 1
        for _src, dst, _sim in edge_tuples:
            degree[dst] = degree.get(dst, 0) + 1

        nodes: List[Dict[str, Any]] = []
        for card in card_by_id.values():
            note = card.note
            term = ""
            if note and note.fields:
                for raw_f in note.fields:
                    cleaned = clean_text(raw_f)
                    if cleaned:
                        term = cleaned
                        break
            label = _short_label(term) or f"Thẻ #{card.id}"
            nodes.append(
                {
                    "id": card.id,
                    "deck_id": card.deck_id,
                    "note_id": card.note_id,
                    "label": label,
                    "term": _short_label(term, 120),
                    "mastery_level": mastery_level_of(card),
                    "degree": degree.get(card.id, 0),
                    "cluster_id": cluster_map.get(card.id, -1),
                    "reps": card.reps or 0,
                    "lapses": card.lapses or 0,
                    "ivl": card.ivl or 0,
                    "queue": card.queue,
                }
            )
        return nodes, cluster_map, degree

    @staticmethod
    async def get_graph(
        db: AsyncSession,
        user_id: str,
        deck_id: int,
    ) -> Dict[str, Any]:
        """
        Return the knowledge graph of a deck.

        Payload: ``{ nodes, edges, clusters, stats }``.

        A deck that has never been built returns an empty graph instead of a
        forest of disconnected nodes.
        """
        loaded = await KnowledgeNetworkService._load_network(db, user_id, deck_id)
        if loaded is None:
            return KnowledgeNetworkService._empty_graph(deck_id)

        card_by_id, edge_tuples = loaded
        nodes, cluster_map, _degree = KnowledgeNetworkService._build_nodes(
            card_by_id, edge_tuples
        )
        card_ids = list(card_by_id.keys())

        # Average similarity per cluster, used for the "cluster cohesion" metric.
        sim_sum: Dict[int, float] = {}
        sim_count: Dict[int, int] = {}
        for src, dst, sim in edge_tuples:
            cid = cluster_map.get(src)
            if cid is None:
                continue
            sim_sum[cid] = sim_sum.get(cid, 0.0) + sim
            sim_count[cid] = sim_count.get(cid, 0) + 1

        edges: List[Dict[str, Any]] = [
            {
                "source": src,
                "target": dst,
                "similarity": round(float(sim), 4),
                "cluster_id": cluster_map.get(src, -1),
            }
            for src, dst, sim in edge_tuples
        ]

        cluster_ids = sorted({cluster_map.get(cid, -1) for cid in card_ids})
        clusters = [
            {
                "id": cid,
                "size": sum(1 for c in card_ids if cluster_map.get(c, -1) == cid),
                "avg_similarity": round(sim_sum.get(cid, 0.0) / sim_count[cid], 4)
                if sim_count.get(cid)
                else 0.0,
            }
            for cid in cluster_ids
        ]

        return {
            "deck_id": deck_id,
            "nodes": nodes,
            "edges": edges,
            "clusters": clusters,
            "stats": {
                "total_nodes": len(nodes),
                "total_edges": len(edges),
                "total_clusters": len(clusters),
                "threshold": settings.KN_SIMILARITY_THRESHOLD,
                "top_k": settings.KN_TOP_K,
            },
        }

    @staticmethod
    def _empty_graph(deck_id: int) -> Dict[str, Any]:
        """Payload of a deck whose knowledge network has not been built yet."""
        return {
            "deck_id": deck_id,
            "nodes": [],
            "edges": [],
            "clusters": [],
            "stats": {
                "total_nodes": 0,
                "total_edges": 0,
                "total_clusters": 0,
                "threshold": settings.KN_SIMILARITY_THRESHOLD,
                "top_k": settings.KN_TOP_K,
            },
        }

    # ------------------------------------------------------------------
    # Analysis
    # ------------------------------------------------------------------

    @staticmethod
    async def get_analysis(
        db: AsyncSession,
        user_id: str,
        deck_id: int,
    ) -> Dict[str, Any]:
        """
        Analyse the knowledge graph of a deck.

        Returns three sections:
          clusters      - the knowledge clusters with their size and cohesion
          isolated      - cards with no relation at all (fragmented knowledge)
          weak_hub      - highly connected cards the user has not mastered

        The raw cards and edges are loaded once through ``_load_network``
        instead of going through ``get_graph``: rebuilding the whole graph
        payload only to throw it away would double the query cost.
        """
        loaded = await KnowledgeNetworkService._load_network(db, user_id, deck_id)
        if loaded is None:
            return {
                "deck_id": deck_id,
                "clusters": [],
                "isolated": [],
                "weak_hub": [],
                "summary": {
                    "total_nodes": 0,
                    "total_edges": 0,
                    "isolated_count": 0,
                    "weak_hub_count": 0,
                    "cluster_count": 0,
                    "largest_cluster": 0,
                },
            }

        card_by_id, edge_tuples = loaded
        nodes, cluster_map, degree = KnowledgeNetworkService._build_nodes(
            card_by_id, edge_tuples
        )

        # Cluster cohesion: average similarity inside each cluster & hub weights.
        sim_sum: Dict[int, float] = {}
        sim_count: Dict[int, int] = {}
        internal_weight: Dict[int, float] = {}
        for src, dst, sim in edge_tuples:
            cid_src = cluster_map.get(src)
            cid_dst = cluster_map.get(dst)
            if cid_src is None or cid_src != cid_dst:
                continue
            sim_sum[cid_src] = sim_sum.get(cid_src, 0.0) + sim
            sim_count[cid_src] = sim_count.get(cid_src, 0) + 1
            internal_weight[src] = internal_weight.get(src, 0.0) + sim
            internal_weight[dst] = internal_weight.get(dst, 0.0) + sim

        by_cluster: Dict[int, List[Dict[str, Any]]] = {}
        for node in nodes:
            by_cluster.setdefault(node["cluster_id"], []).append(node)

        cluster_payload = []
        for cid, members in by_cluster.items():
            # Name the cluster after its central hub (strongest internal links).
            candidates = [m for m in members if m["term"]]
            hub = max(
                candidates,
                key=lambda m: (
                    round(internal_weight.get(m["id"], 0.0), 4),
                    m.get("degree", 0),
                    -len(m["term"]),
                ),
                default=None,
            )
            representative = _short_label(hub["term"], 42) if hub else ""
            cluster_payload.append(
                {
                    "id": cid,
                    "size": len(members),
                    "avg_similarity": round(sim_sum.get(cid, 0.0) / sim_count[cid], 4)
                    if sim_count.get(cid)
                    else 0.0,
                    "representative": representative,
                    "members": [
                        {"id": m["id"], "label": m["label"], "mastery_level": m["mastery_level"]}
                        for m in members
                    ],
                }
            )
        cluster_payload.sort(key=lambda c: c["size"], reverse=True)

        isolated = [
            {
                "id": n["id"],
                "label": n["label"],
                "mastery_level": n["mastery_level"],
                "cluster_id": n["cluster_id"],
            }
            for n in nodes
            if degree.get(n["id"], 0) == 0
        ]

        # A "hub" is a card with many links; a "weak hub" is one the user
        # has not consolidated yet (new / learning / many lapses).
        weak_mastery = {"new", "learning", "weak"}
        weak_hub = [
            {
                "id": n["id"],
                "label": n["label"],
                "degree": n["degree"],
                "mastery_level": n["mastery_level"],
                "lapses": n["lapses"],
                "cluster_id": n["cluster_id"],
            }
            for n in nodes
            if n["degree"] >= 2 and n["mastery_level"] in weak_mastery
        ]
        weak_hub.sort(key=lambda n: n["degree"], reverse=True)

        return {
            "deck_id": deck_id,
            "clusters": cluster_payload,
            "isolated": isolated,
            "weak_hub": weak_hub,
            "summary": {
                "total_nodes": len(nodes),
                "total_edges": len(edge_tuples),
                "isolated_count": len(isolated),
                "weak_hub_count": len(weak_hub),
                "cluster_count": len(cluster_payload),
                "largest_cluster": cluster_payload[0]["size"] if cluster_payload else 0,
            },
        }

    # ------------------------------------------------------------------
    # Eligibility
    # ------------------------------------------------------------------

    @staticmethod
    async def get_eligibility(
        db: AsyncSession,
        user_id: str,
        deck_id: int,
    ) -> Dict[str, Any]:
        """
        Check whether the deck can be turned into a knowledge network.

        ``has_images`` is true when any card of the deck relies on a picture.
        The BGE-M3 model only understands text, so such decks are flagged with
        a warning for the user.
        """
        deck_ids = await DeckService.get_deck_and_child_ids(db, user_id, deck_id)

        # The picture detection is done in SQL: a deck tree can hold tens of
        # thousands of cards and pulling every note field into Python would
        # take seconds on each page load.
        total_cards = (
            await db.execute(
                select(func.count(Card.id)).where(
                    Card.user_id == user_id, Card.deck_id.in_(deck_ids)
                )
            )
        ).scalar() or 0

        has_images = False
        has_text = False
        if total_cards:
            # A note holds its fields as a JSON array; the LIKE test looks for
            # the "<img" marker anywhere inside it.
            image_count = (
                await db.execute(
                    select(func.count(Note.id))
                    .join(Card, Card.note_id == Note.id)
                    .where(
                        Card.user_id == user_id,
                        Card.deck_id.in_(deck_ids),
                        func.lower(func.cast(Note.fields, String)).like("%<img%"),
                    )
                )
            ).scalar() or 0
            has_images = image_count > 0

            # A note carries no usable text when every field is empty.
            text_count = (
                await db.execute(
                    select(func.count(Note.id))
                    .join(Card, Card.note_id == Note.id)
                    .where(
                        Card.user_id == user_id,
                        Card.deck_id.in_(deck_ids),
                        func.length(func.trim(func.replace(func.cast(Note.fields, String), '["", ""]', ""))) > 0,
                    )
                )
            ).scalar() or 0
            has_text = text_count > 0

        # The number of embedded cards of the SCOPE (this deck and its
        # subdecks): a vector belongs to the card, so it can be reused by
        # several networks.
        embedded = await VectorStore(db).count_for_deck(user_id, deck_ids)

        # A network exists for this exact deck when it has been built: the
        # marker is stored under the deck id it was built for.
        has_network = (
            await db.execute(
                select(func.count(KnowledgeNetwork.id)).where(
                    KnowledgeNetwork.user_id == user_id,
                    KnowledgeNetwork.deck_id == deck_id,
                )
            )
        ).scalar() or 0

        return {
            "deck_id": deck_id,
            "total_cards": total_cards,
            "embedded_cards": embedded,
            "has_network": bool(has_network),
            "has_images": has_images,
            "has_text": has_text,
            "is_ready": bool(has_network),
            "threshold": settings.KN_SIMILARITY_THRESHOLD,
            "top_k": settings.KN_TOP_K,
        }
