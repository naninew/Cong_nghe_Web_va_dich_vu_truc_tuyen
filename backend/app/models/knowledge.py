"""
Knowledge Network Database Models.

Stores the semantic embedding of every flashcard and the KNN-derived edges
that make up the knowledge graph.

The embedding column is stored natively as a pgvector ``Vector`` on PostgreSQL.
On other dialects (the SQLite test database) it degrades to a JSON column so
the schema can still be created; the Knowledge Network services transparently
fall back to a numpy brute-force KNN implementation in that case.
"""

from datetime import datetime

from sqlalchemy import (
    Column,
    String,
    Float,
    BigInteger,
    Integer,
    ForeignKey,
    DateTime,
    Index,
    JSON,
    TypeDecorator,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from ..db.session import Base
from ..core.config import settings


def _new_id() -> int:
    """Generate a 13-digit id, consistent with the other BigInteger tables."""
    import uuid

    return int(str(uuid.uuid4().int)[:13])


class VectorType(TypeDecorator):
    """
    Stores a float vector as a native pgvector column on PostgreSQL and as a
    JSON array everywhere else.

    ``impl`` is the generic type used for schema creation and for dialects
    without pgvector support; the PostgreSQL branch is handled by the
    ``load_dialect_impl`` hook.
    """

    impl = JSON
    cache_ok = True

    def __init__(self, dim: int = None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.dim = dim or settings.EMBEDDING_DIM

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            try:
                from pgvector.sqlalchemy import Vector

                return dialect.type_descriptor(Vector(self.dim))
            except ImportError:  # pragma: no cover - pgvector not installed
                return dialect.type_descriptor(JSON())
        return dialect.type_descriptor(JSON())

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if dialect.name == "postgresql":
            return [float(v) for v in value]
        return [float(v) for v in value]

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        if isinstance(value, (list, tuple)):
            return [float(v) for v in value]
        return value


class CardEmbedding(Base):
    """
    One dense semantic vector per flashcard.

    ``deck_id`` is the deck the card physically belongs to, never the deck
    whose network was built. The semantic vector of a card does not depend on
    the scope it was compared in, so a vector is stored once and reused by
    every network that contains the card. Building a parent deck therefore
    never steals the embeddings of its subdecks.
    """

    __tablename__ = "card_embeddings"

    id = Column(BigInteger, primary_key=True, default=_new_id)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    deck_id = Column(BigInteger, ForeignKey("decks.id", ondelete="CASCADE"), nullable=False, index=True)
    card_id = Column(BigInteger, ForeignKey("cards.id", ondelete="CASCADE"), nullable=False, unique=True)
    note_id = Column(BigInteger, ForeignKey("notes.id", ondelete="CASCADE"), nullable=False, index=True)
    content_hash = Column(String(64), nullable=False)  # sha256 of the embedded text
    model = Column(String(128), nullable=False)        # embedding model identifier
    embedding = Column(VectorType(settings.EMBEDDING_DIM), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    __table_args__ = (
        Index("idx_card_embeddings_user_deck", "user_id", "deck_id"),
    )


class KnowledgeNetwork(Base):
    """
    Marker of a built knowledge network.

    A network exists as soon as it has been built, even when it contains no
    edge at all (a deck with a single card has no neighbour). The marker is
    therefore stored separately from the edges themselves.
    """

    __tablename__ = "knowledge_networks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    deck_id = Column(BigInteger, ForeignKey("decks.id", ondelete="CASCADE"), nullable=False, index=True)
    model = Column(String(128), nullable=False)        # embedding model used
    card_count = Column(Integer, nullable=False, default=0)
    edge_count = Column(Integer, nullable=False, default=0)
    built_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (
        UniqueConstraint("user_id", "deck_id", name="uq_knowledge_network_user_deck"),
        Index("idx_knowledge_networks_user_deck", "user_id", "deck_id"),
    )


class KnowledgeEdge(Base):
    """
    A directed KNN relation between two flashcards, materialised at build time.

    ``similarity`` is the cosine similarity between the two embeddings and is
    always >= the configured threshold (KN_SIMILARITY_THRESHOLD).

    ``deck_id`` is the deck whose network was built. Each deck owns its own
    set of edges: the relations of a parent deck are computed over the whole
    subdeck tree and therefore differ from the relations of its children.
    The uniqueness is per deck so that two networks can both contain the same
    pair of cards.
    """

    __tablename__ = "knowledge_edges"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    deck_id = Column(BigInteger, ForeignKey("decks.id", ondelete="CASCADE"), nullable=False, index=True)
    source_card_id = Column(BigInteger, ForeignKey("cards.id", ondelete="CASCADE"), nullable=False)
    target_card_id = Column(BigInteger, ForeignKey("cards.id", ondelete="CASCADE"), nullable=False)
    similarity = Column(Float, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (
        UniqueConstraint(
            "deck_id", "source_card_id", "target_card_id", name="uq_knowledge_edge_pair"
        ),
        Index("idx_knowledge_edges_user_deck", "user_id", "deck_id"),
        Index("idx_knowledge_edges_source", "source_card_id"),
        Index("idx_knowledge_edges_target", "target_card_id"),
    )


__all__ = ["CardEmbedding", "KnowledgeEdge", "KnowledgeNetwork", "VectorType"]
