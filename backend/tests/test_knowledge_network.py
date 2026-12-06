"""
Tests for the Knowledge Network feature.

Covers:
  - the vector store (upsert, incremental updates, KNN retrieval)
  - the cosine similarity threshold boundary (0.7)
  - the knowledge-driven new-card ordering (both branches)
  - picture detection used to warn the user about image-based decks
  - the graph payload and the analysis sections

The tests run on SQLite, where the vector column is a JSON array and the KNN
search falls back to a numpy brute-force implementation. The semantics are the
same as the pgvector path used in production.
"""

import uuid

import numpy as np
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import AsyncSessionLocal, Base, engine
from app.models.card import Card, Note
from app.models.deck import Deck
from app.models.knowledge import KnowledgeEdge
from app.models.notetype import Notetype, NotetypeField, NotetypeTemplate
from app.models.user import User
from app.services.kn.embedding import EmbeddingService, clean_text, content_hash
from app.services.kn.graph_service import KnowledgeNetworkService, mastery_level_of
from app.services.kn.study_order import KnowledgeStudyOrder
from app.services.kn.vector_store import VectorStore


# --- Fixtures ---------------------------------------------------------------


async def _ensure_schema():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


@pytest.fixture
async def session():
    await _ensure_schema()
    async with AsyncSessionLocal() as db:
        yield db


async def _make_user(db) -> User:
    user = User(
        email=f"kn_{uuid.uuid4().hex[:8]}@example.com",
        display_name="Knowledge Tester",
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


async def _make_deck(db, user, name="KN Deck") -> Deck:
    deck = Deck(
        id=int(str(uuid.uuid4().int)[:13]),
        user_id=user.id,
        name=name,
    )
    db.add(deck)
    await db.commit()
    await db.refresh(deck)
    return deck


async def _make_notetype(db, user) -> Notetype:
    notetype = Notetype(
        id=int(str(uuid.uuid4().int)[:13]),
        user_id=user.id,
        name="Basic",
        css="",
    )
    db.add(notetype)
    await db.flush()
    db.add(NotetypeField(notetype_id=notetype.id, name="Expression", ord=0))
    db.add(NotetypeField(notetype_id=notetype.id, name="Meaning", ord=1))
    db.add(
        NotetypeTemplate(
            notetype_id=notetype.id,
            name="Card 1",
            ord=0,
            qfmt="{{Expression}}",
            afmt="{{FrontSide}}<hr id=answer>{{Meaning}}",
        )
    )
    await db.commit()
    await db.refresh(notetype)
    return notetype


async def _make_card(
    db,
    user,
    deck,
    notetype,
    expression: str,
    meaning: str = "some meaning",
    queue: int = 0,
    reps: int = 0,
    ivl: int = 0,
    lapses: int = 0,
) -> Card:
    note = Note(
        id=int(str(uuid.uuid4().int)[:13]),
        user_id=user.id,
        notetype_id=notetype.id,
        guid=str(uuid.uuid4()),
        fields=[expression, meaning],
        tags=[],
    )
    db.add(note)
    await db.flush()

    card = Card(
        id=int(str(uuid.uuid4().int)[:13]),
        user_id=user.id,
        note_id=note.id,
        deck_id=deck.id,
        ord=0,
        type=0 if queue == 0 else 2,
        queue=queue,
        due=0,
        ivl=ivl,
        factor=2500,
        reps=reps,
        lapses=lapses,
        left=0,
    )
    db.add(card)
    await db.commit()
    await db.refresh(card)
    return card


def _unit_vector(values: list) -> list:
    vec = np.asarray(values, dtype=np.float32)
    norm = np.linalg.norm(vec)
    if norm:
        vec = vec / norm
    return vec.tolist()


# --- Text cleaning ----------------------------------------------------------


def test_clean_text_strips_markup_and_media():
    raw = '<div class="x">Hello <b>World</b></div>[sound:audio.mp]<img src="pic.png">'
    cleaned = clean_text(raw)
    assert "Hello World" in cleaned
    assert "<" not in cleaned
    assert "[sound:" not in cleaned
    assert "<img" not in cleaned


def test_build_card_text_joins_meaning_and_examples():
    text = EmbeddingService.build_card_text(
        "inu", "con cho", ["con cho la dong vat", "gan gui"]
    )
    assert "inu" in text
    assert "con cho" in text
    assert "gan gui" in text


def test_content_hash_is_stable_and_content_sensitive():
    assert content_hash("abc") == content_hash("abc")
    assert content_hash("abc") != content_hash("abd")


# --- Vector store -----------------------------------------------------------


@pytest.mark.asyncio
async def test_vector_store_upsert_and_incremental_update(session):
    user = await _make_user(session)
    deck = await _make_deck(session, user)
    notetype = await _make_notetype(session, user)
    card = await _make_card(session, user, deck, notetype, "cat")

    store = VectorStore(session)
    vector = _unit_vector([1.0, 0.0, 0.0])

    written = await store.upsert_cards(
        user.id,
        deck.id,
        [{"card_id": card.id, "note_id": card.note_id, "content_hash": "h1", "vector": vector}],
        "test-model",
    )
    assert written == 1

    # Same hash -> nothing rewritten
    written_again = await store.upsert_cards(
        user.id,
        deck.id,
        [{"card_id": card.id, "note_id": card.note_id, "content_hash": "h1", "vector": vector}],
        "test-model",
    )
    assert written_again == 0

    # Changed hash -> rewritten
    written_changed = await store.upsert_cards(
        user.id,
        deck.id,
        [{"card_id": card.id, "note_id": card.note_id, "content_hash": "h2", "vector": vector}],
        "test-model",
    )
    assert written_changed == 1

    stored = await store.get_by_card_ids(user.id, [card.id])
    assert card.id in stored
    assert len(stored[card.id]) == 3


@pytest.mark.asyncio
async def test_knn_respects_similarity_threshold(session):
    """
    Two neighbours with cosine similarity 0.85 and 0.65 must be separated by
    the 0.7 threshold.
    """
    user = await _make_user(session)
    deck = await _make_deck(session, user)
    notetype = await _make_notetype(session, user)

    target = await _make_card(session, user, deck, notetype, "target")
    close = await _make_card(session, user, deck, notetype, "close")
    far = await _make_card(session, user, deck, notetype, "far")
    other = await _make_card(session, user, deck, notetype, "other")

    # target = [1, 0, 0]
    # close  -> cosine 0.85 with target
    # far    -> cosine 0.65 with target
    # other  -> orthogonal
    close_vec = _unit_vector([0.85, 0.5267826876426370, 0.0])
    far_vec = _unit_vector([0.65, 0.7599342076778894, 0.0])
    other_vec = _unit_vector([0.0, 0.0, 1.0])
    target_vec = _unit_vector([1.0, 0.0, 0.0])

    store = VectorStore(session)
    await store.upsert_cards(
        user.id,
        deck.id,
        [
            {"card_id": target.id, "note_id": target.note_id, "content_hash": "t", "vector": target_vec},
            {"card_id": close.id, "note_id": close.note_id, "content_hash": "c", "vector": close_vec},
            {"card_id": far.id, "note_id": far.note_id, "content_hash": "f", "vector": far_vec},
            {"card_id": other.id, "note_id": other.note_id, "content_hash": "o", "vector": other_vec},
        ],
        "test-model",
    )

    neighbours = await store.knn(user.id, deck.id, target.id, k=10, threshold=0.7)
    neighbour_ids = [cid for cid, _sim in neighbours]

    assert close.id in neighbour_ids
    assert far.id not in neighbour_ids
    assert other.id not in neighbour_ids
    assert target.id not in neighbour_ids

    # With a lower threshold the far card joins the result set.
    neighbours_low = await store.knn(user.id, deck.id, target.id, k=10, threshold=0.5)
    low_ids = [cid for cid, _sim in neighbours_low]
    assert far.id in low_ids


@pytest.mark.asyncio
async def test_knn_respects_top_k(session):
    user = await _make_user(session)
    deck = await _make_deck(session, user)
    notetype = await _make_notetype(session, user)

    target = await _make_card(session, user, deck, notetype, "target")
    neighbours = []
    for i in range(5):
        neighbours.append(await _make_card(session, user, deck, notetype, f"n{i}"))

    store = VectorStore(session)
    items = [
        {
            "card_id": target.id,
            "note_id": target.note_id,
            "content_hash": "t",
            "vector": _unit_vector([1.0, 0.0, 0.0]),
        }
    ]
    for i, card in enumerate(neighbours):
        # All very similar to the target
        vec = _unit_vector([0.99, 0.141, 0.0])
        items.append(
            {"card_id": card.id, "note_id": card.note_id, "content_hash": f"n{i}", "vector": vec}
        )
    await store.upsert_cards(user.id, deck.id, items, "test-model")

    result = await store.knn(user.id, deck.id, target.id, k=2, threshold=0.7)
    assert len(result) == 2


# --- Clustering -------------------------------------------------------------


def test_compute_clusters_groups_connected_cards():
    card_ids = [1, 2, 3, 4]
    edges = [(1, 2, 0.9), (2, 3, 0.85)]
    clusters = KnowledgeNetworkService.compute_clusters(card_ids, edges)
    assert clusters[1] == clusters[2] == clusters[3]
    assert clusters[4] != clusters[1]


def test_mastery_level_mapping():
    class FakeCard:
        def __init__(self, queue, ivl=0, reps=0, lapses=0):
            self.queue = queue
            self.ivl = ivl
            self.reps = reps
            self.lapses = lapses

    assert mastery_level_of(FakeCard(0)) == "new"
    assert mastery_level_of(FakeCard(1)) == "learning"
    assert mastery_level_of(FakeCard(2, ivl=30)) == "mastered"
    assert mastery_level_of(FakeCard(2, ivl=10)) == "strong"
    assert mastery_level_of(FakeCard(2, ivl=2)) == "weak"
    assert mastery_level_of(FakeCard(2, ivl=30, lapses=5)) == "weak"


# --- Study ordering ---------------------------------------------------------


@pytest.mark.asyncio
async def test_next_new_card_prefers_strongest_relation(session):
    """
    With two new cards linked to studied cards, the new card of the strongest
    relation must be selected.
    """
    user = await _make_user(session)
    deck = await _make_deck(session, user)
    notetype = await _make_notetype(session, user)

    studied = await _make_card(session, user, deck, notetype, "studied", queue=2, reps=3, ivl=10)
    new_strong = await _make_card(session, user, deck, notetype, "new strong")
    new_weak = await _make_card(session, user, deck, notetype, "new weak")

    session.add_all(
        [
            KnowledgeEdge(
                user_id=user.id,
                deck_id=deck.id,
                source_card_id=studied.id,
                target_card_id=new_weak.id,
                similarity=0.72,
            ),
            KnowledgeEdge(
                user_id=user.id,
                deck_id=deck.id,
                source_card_id=studied.id,
                target_card_id=new_strong.id,
                similarity=0.95,
            ),
        ]
    )
    await session.commit()

    picked = await KnowledgeStudyOrder.next_new_card(session, user.id, deck.id)
    assert picked is not None
    assert picked.id == new_strong.id


@pytest.mark.asyncio
async def test_next_new_card_falls_back_when_no_relation(session):
    """
    When every relative has already been studied (or the card has no link at
    all), any unlearned card of the deck is returned.
    """
    user = await _make_user(session)
    deck = await _make_deck(session, user)
    notetype = await _make_notetype(session, user)

    studied = await _make_card(session, user, deck, notetype, "studied", queue=2, reps=3, ivl=10)
    lonely_new = await _make_card(session, user, deck, notetype, "lonely new")
    other_studied = await _make_card(session, user, deck, notetype, "other studied", queue=2, reps=1)

    # The only edge links two already studied cards.
    session.add(
        KnowledgeEdge(
            user_id=user.id,
            deck_id=deck.id,
            source_card_id=studied.id,
            target_card_id=other_studied.id,
            similarity=0.99,
        )
    )
    await session.commit()

    picked = await KnowledgeStudyOrder.next_new_card(session, user.id, deck.id)
    assert picked is not None
    assert picked.id == lonely_new.id


@pytest.mark.asyncio
async def test_next_new_card_returns_none_when_no_new_cards(session):
    user = await _make_user(session)
    deck = await _make_deck(session, user)
    notetype = await _make_notetype(session, user)
    await _make_card(session, user, deck, notetype, "already", queue=2, reps=1)

    picked = await KnowledgeStudyOrder.next_new_card(session, user.id, deck.id)
    assert picked is None


# --- Eligibility (picture detection) ----------------------------------------


@pytest.mark.asyncio
async def test_eligibility_detects_images(session):
    user = await _make_user(session)
    deck = await _make_deck(session, user)
    notetype = await _make_notetype(session, user)

    # A card whose note carries an <img> tag
    note = Note(
        id=int(str(uuid.uuid4().int)[:13]),
        user_id=user.id,
        notetype_id=notetype.id,
        guid=str(uuid.uuid4()),
        fields=['<img src="cat.png">', "a cat"],
        tags=[],
    )
    session.add(note)
    await session.flush()
    session.add(
        Card(
            id=int(str(uuid.uuid4().int)[:13]),
            user_id=user.id,
            note_id=note.id,
            deck_id=deck.id,
            ord=0,
            type=0,
            queue=0,
            due=0,
            ivl=0,
            factor=2500,
            reps=0,
            lapses=0,
            left=0,
        )
    )
    await session.commit()

    eligibility = await KnowledgeNetworkService.get_eligibility(session, user.id, deck.id)
    assert eligibility["has_images"] is True
    assert eligibility["total_cards"] == 1
    assert eligibility["has_text"] is True


@pytest.mark.asyncio
async def test_eligibility_without_images(session):
    user = await _make_user(session)
    deck = await _make_deck(session, user)
    notetype = await _make_notetype(session, user)
    await _make_card(session, user, deck, notetype, "plain card", "plain meaning")

    eligibility = await KnowledgeNetworkService.get_eligibility(session, user.id, deck.id)
    assert eligibility["has_images"] is False
    assert eligibility["total_cards"] == 1
    assert eligibility["has_text"] is True


# --- Graph payload and analysis --------------------------------------------


@pytest.mark.asyncio
async def test_graph_and_analysis_payloads(session):
    user = await _make_user(session)
    deck = await _make_deck(session, user)
    notetype = await _make_notetype(session, user)

    a = await _make_card(session, user, deck, notetype, "alpha", queue=2, reps=3, ivl=30)
    b = await _make_card(session, user, deck, notetype, "beta", queue=2, reps=2, ivl=5)
    c = await _make_card(session, user, deck, notetype, "gamma")
    lonely = await _make_card(session, user, deck, notetype, "lonely")

    session.add_all(
        [
            KnowledgeEdge(
                user_id=user.id,
                deck_id=deck.id,
                source_card_id=a.id,
                target_card_id=b.id,
                similarity=0.91,
            ),
            KnowledgeEdge(
                user_id=user.id,
                deck_id=deck.id,
                source_card_id=b.id,
                target_card_id=c.id,
                similarity=0.75,
            ),
        ]
    )
    await session.commit()

    graph = await KnowledgeNetworkService.get_graph(session, user.id, deck.id)
    assert graph["stats"]["total_nodes"] == 4
    assert graph["stats"]["total_edges"] == 2

    node_by_id = {n["id"]: n for n in graph["nodes"]}
    assert node_by_id[a.id]["degree"] == 1
    assert node_by_id[b.id]["degree"] == 2
    assert node_by_id[lonely.id]["degree"] == 0
    assert node_by_id[a.id]["mastery_level"] == "mastered"
    assert node_by_id[c.id]["mastery_level"] == "new"

    analysis = await KnowledgeNetworkService.get_analysis(session, user.id, deck.id)
    assert analysis["summary"]["total_nodes"] == 4
    assert analysis["summary"]["isolated_count"] == 1
    isolated_ids = [n["id"] for n in analysis["isolated"]]
    assert lonely.id in isolated_ids
    assert analysis["summary"]["cluster_count"] >= 2
    # b has the most links but is not consolidated yet -> weak hub
    weak_ids = [n["id"] for n in analysis["weak_hub"]]
    assert b.id in weak_ids
