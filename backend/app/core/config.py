"""
Application Configuration Settings.
Loads environment variables using Pydantic Settings.
"""

from typing import List, Union
from pydantic_settings import BaseSettings
from pydantic import AnyHttpUrl, validator


class Settings(BaseSettings):
    PROJECT_NAME: str = "Memora Anki Web Platform"
    API_V1_STR: str = "/api/v1"
    ENVIRONMENT: str = "development"

    # Security & Tokens
    SECRET_KEY: str = "09d25e094faa6ca2556c818166b7a9563b93f7099f6f0f4caa6cf63b88e8d3e7"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 1 day
    REFRESH_TOKEN_EXPIRE_DAYS: int = 14

    # Google OAuth
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    ENABLE_DEV_LOGIN: bool = True

    # Database & Cache
    DATABASE_URL: str = "sqlite+aiosqlite:///./memora.db"
    # When deployed with postgres: postgresql+asyncpg://postgres:postgres_secret@postgres:5432/memora_db
    REDIS_URL: str = ""
    INSTANCE_NAME: str = ""
    AUTO_SEED_DEMO_DATA: bool = True

    # CORS
    CORS_ORIGINS: List[str] = [
        "http://localhost",
        "https://localhost",
        "http://127.0.0.1",
        "http://localhost:3000",
        "http://localhost:5173",
        "http://localhost:8080",
        "http://127.0.0.1:5173",
    ]

    # Media Storage
    MEDIA_DIR: str = "./media"

    # --- Knowledge Network: Embedding ---
    EMBEDDING_MODEL_NAME: str = "BAAI/bge-m3"
    EMBEDDING_MODEL_PATH: str = "./models/bge-m3"
    EMBEDDING_DIM: int = 1024
    # "cuda" uses the NVIDIA GPU; "cpu" is the fallback. Set it to "auto" to
    # pick the GPU when one is available.
    EMBEDDING_DEVICE: str = "auto"
    EMBEDDING_BATCH_SIZE: int = 32
    EMBEDDING_MAX_LENGTH: int = 512

    # --- Knowledge Network: Graph parameters ---
    KN_TOP_K: int = 10
    KN_SIMILARITY_THRESHOLD: float = 0.64
    KN_SEMANTIC_WEIGHT: float = 0.70
    KN_LEXICAL_WEIGHT: float = 0.30
    # A deck (with its subdecks) larger than this cannot be turned into a
    # knowledge network in one go: the KNN pass is quadratic on the SQLite
    # fallback and the resulting graph would not fit in a browser.
    KN_MAX_BUILD_CARDS: int = 5000

    class Config:
        env_file = ".env"
        case_sensitive = True
        extra = "ignore"


settings = Settings()
