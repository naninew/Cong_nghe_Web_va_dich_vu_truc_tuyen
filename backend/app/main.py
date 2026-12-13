"""
FastAPI Main Application Entrypoint.
Configures CORS, middleware, static media, and mounts API v1 routes.
"""

import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import inspect, text

from .core.config import settings
from .db.session import engine, Base
from .api.v1 import api_router


def _ensure_schema_columns(sync_conn):
    """Idempotently add newly introduced columns on existing databases."""
    inspector = inspect(sync_conn)
    if "users" in inspector.get_table_names():
        cols = {c["name"] for c in inspector.get_columns("users")}
        if "daily_goal" not in cols:
            sync_conn.execute(text("ALTER TABLE users ADD COLUMN daily_goal INTEGER NOT NULL DEFAULT 50"))
        if "username" not in cols:
            sync_conn.execute(text("ALTER TABLE users ADD COLUMN username VARCHAR(64)"))
        if "password_hash" not in cols:
            sync_conn.execute(text("ALTER TABLE users ADD COLUMN password_hash VARCHAR(255)"))
        if "preferred_scheduler" not in cols:
            sync_conn.execute(
                text("ALTER TABLE users ADD COLUMN preferred_scheduler VARCHAR(16) NOT NULL DEFAULT 'fsrs'")
            )
        if sync_conn.dialect.name == "postgresql":
            sync_conn.execute(text("ALTER TABLE users ALTER COLUMN email DROP NOT NULL"))
        sync_conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ix_users_username ON users (username)"))

        # Backfill missing usernames for legacy accounts so they remain accessible
        rows = sync_conn.execute(
            text("SELECT id, email, username FROM users WHERE username IS NULL OR username = ''")
        ).fetchall()
        existing_usernames = {
            r[0]
            for r in sync_conn.execute(
                text("SELECT username FROM users WHERE username IS NOT NULL AND username != ''")
            ).fetchall()
        }
        for uid, email, _ in rows:
            base = (email.split("@")[0] if email and "@" in email else f"user_{uid[:6]}").lower()
            base = "".join(ch if ch.isalnum() or ch in "_.-" else "_" for ch in base)[:24] or f"user_{uid[:6]}"
            cand = base
            suffix = 1
            while cand in existing_usernames:
                cand = f"{base}_{suffix}"
                suffix += 1
            existing_usernames.add(cand)
            sync_conn.execute(
                text("UPDATE users SET username = :uname WHERE id = :uid"),
                {"uname": cand, "uid": uid},
            )


def _ensure_knowledge_constraints(sync_conn):
    """
    Adapt the knowledge tables to the "one network per deck" model.

    Older databases were created with a unique constraint on the card pair
    alone, which prevents two networks (a parent and its child) from holding
    the same relation. The constraint is now scoped per deck.

    SQLite cannot drop a constraint, so the table is rebuilt there.
    """
    inspector = inspect(sync_conn)
    if "knowledge_edges" not in inspector.get_table_names():
        return

    existing = {
        u["name"]: u for u in inspector.get_unique_constraints("knowledge_edges")
    }
    if "uq_knowledge_edge_pair" not in existing:
        return

    dialect = sync_conn.dialect.name
    if dialect == "sqlite":
        # Rebuild the table with the new constraint.
        sync_conn.execute(text("ALTER TABLE knowledge_edges RENAME TO knowledge_edges_old"))
        sync_conn.execute(
            text(
                """
                CREATE TABLE knowledge_edges (
                    id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
                    user_id VARCHAR(36) NOT NULL,
                    deck_id BIGINT NOT NULL,
                    source_card_id BIGINT NOT NULL,
                    target_card_id BIGINT NOT NULL,
                    similarity FLOAT NOT NULL,
                    created_at DATETIME NOT NULL,
                    CONSTRAINT uq_knowledge_edge_pair
                        UNIQUE (deck_id, source_card_id, target_card_id),
                    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE,
                    FOREIGN KEY(deck_id) REFERENCES decks (id) ON DELETE CASCADE,
                    FOREIGN KEY(source_card_id) REFERENCES cards (id) ON DELETE CASCADE,
                    FOREIGN KEY(target_card_id) REFERENCES cards (id) ON DELETE CASCADE
                )
                """
            )
        )
        sync_conn.execute(
            text(
                "INSERT INTO knowledge_edges "
                "(id, user_id, deck_id, source_card_id, target_card_id, similarity, created_at) "
                "SELECT id, user_id, deck_id, source_card_id, target_card_id, similarity, created_at "
                "FROM knowledge_edges_old"
            )
        )
        sync_conn.execute(text("DROP TABLE knowledge_edges_old"))
        sync_conn.execute(
            text("CREATE INDEX IF NOT EXISTS idx_knowledge_edges_deck ON knowledge_edges (user_id, deck_id)")
        )
        sync_conn.execute(
            text("CREATE INDEX IF NOT EXISTS idx_knowledge_edges_source ON knowledge_edges (source_card_id)")
        )
        sync_conn.execute(
            text("CREATE INDEX IF NOT EXISTS idx_knowledge_edges_target ON knowledge_edges (target_card_id)")
        )
        return

    sync_conn.execute(
        text("ALTER TABLE knowledge_edges DROP CONSTRAINT uq_knowledge_edge_pair")
    )
    duplicates = sync_conn.execute(
        text(
            "SELECT deck_id, source_card_id, target_card_id, COUNT(*) "
            "FROM knowledge_edges "
            "GROUP BY deck_id, source_card_id, target_card_id "
            "HAVING COUNT(*) > 1 LIMIT 1"
        )
    ).first()
    if duplicates is None:
        sync_conn.execute(
            text(
                "ALTER TABLE knowledge_edges ADD CONSTRAINT uq_knowledge_edge_pair "
                "UNIQUE (deck_id, source_card_id, target_card_id)"
            )
        )


def _ensure_knowledge_network_markers(sync_conn):
    """
    Backfill the network markers of the networks built before the marker
    table existed.

    A network that was built earlier is recognised by its edges. The marker
    is created for those decks so their graph stays readable; decks without
    any edge (a single card has no neighbour) cannot be recovered this way
    and are simply rebuilt by the user.
    """
    inspector = inspect(sync_conn)
    if "knowledge_edges" not in inspector.get_table_names():
        return
    if "knowledge_networks" not in inspector.get_table_names():
        return

    sync_conn.execute(
        text(
            """
            INSERT INTO knowledge_networks
                (user_id, deck_id, model, card_count, edge_count, built_at)
            SELECT e.user_id, e.deck_id, 'unknown', 0, COUNT(*), MAX(e.created_at)
            FROM knowledge_edges e
            WHERE NOT EXISTS (
                SELECT 1 FROM knowledge_networks n
                WHERE n.user_id = e.user_id AND n.deck_id = e.deck_id
            )
            GROUP BY e.user_id, e.deck_id
            """
        )
    )


def _ensure_vector_extension(sync_conn):
    """
    Enable the pgvector extension. Must run BEFORE metadata.create_all() because
    the card_embeddings.embedding column is a Vector type.
    No-op on non-PostgreSQL databases (the SQLite test database falls back to a
    numpy brute-force implementation).
    """
    if sync_conn.dialect.name != "postgresql":
        return
    sync_conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))


def _ensure_vector_schema(sync_conn):
    """Idempotently create the HNSW / composite indexes used by the Knowledge Network."""
    if sync_conn.dialect.name != "postgresql":
        return
    sync_conn.execute(
        text(
            "CREATE INDEX IF NOT EXISTS idx_card_embeddings_hnsw "
            "ON card_embeddings USING hnsw (embedding vector_cosine_ops)"
        )
    )
    sync_conn.execute(
        text(
            "CREATE INDEX IF NOT EXISTS idx_card_embeddings_deck "
            "ON card_embeddings (user_id, deck_id)"
        )
    )
    sync_conn.execute(
        text(
            "CREATE INDEX IF NOT EXISTS idx_knowledge_edges_deck "
            "ON knowledge_edges (user_id, deck_id)"
        )
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Ensure media directory exists
    os.makedirs(settings.MEDIA_DIR, exist_ok=True)
    # Create database tables if they don't exist and apply lightweight column migrations
    async with engine.begin() as conn:
        await conn.run_sync(_ensure_vector_extension)
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(_ensure_schema_columns)
        await conn.run_sync(_ensure_knowledge_constraints)
        await conn.run_sync(_ensure_knowledge_network_markers)
        await conn.run_sync(_ensure_vector_schema)
    yield


app = FastAPI(
    title=settings.PROJECT_NAME,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    lifespan=lifespan,
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allows all origins for local dev and DuckDNS
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static media files mounting
os.makedirs(settings.MEDIA_DIR, exist_ok=True)
app.mount("/media", StaticFiles(directory=settings.MEDIA_DIR), name="media")

# Include API v1 Router
app.include_router(api_router, prefix=settings.API_V1_STR)


@app.get("/api/health")
async def health_check():
    """Health check endpoint for Docker and load balancer probes."""
    return {"status": "healthy", "project": settings.PROJECT_NAME}


@app.get("/")
async def root():
    return {"message": "Welcome to Memora Anki Web Platform API", "docs": "/docs"}
