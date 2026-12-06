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
