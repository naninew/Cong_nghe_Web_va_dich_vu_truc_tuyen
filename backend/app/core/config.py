"""
Application Configuration Settings.
Loads environment variables from the root .env file using Pydantic Settings.
"""

from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict

# Resolve the repository root .env path (backend/app/core/config.py -> repo root)
ROOT_ENV_PATH = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    PROJECT_NAME: str = "Memora Anki Web Platform"
    API_V1_STR: str = "/api/v1"
    ENVIRONMENT: str = "development"

    # Security & JWT Tokens
    SECRET_KEY: str = "09d25e094faa6ca2556c818166b7a9563b93f7099f6f0f4caa6cf63b88e8d3e7"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 1 day
    REFRESH_TOKEN_EXPIRE_DAYS: int = 14

    # Verification / CAPTCHA
    CAPTCHA_ENABLED: bool = True
    CAPTCHA_EXPIRE_SECONDS: int = 300  # 5 minutes
    CAPTCHA_LENGTH: int = 5

    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./memora.db"
    # When deployed with PostgreSQL:
    # postgresql+asyncpg://postgres:postgres_secret@postgres:5432/memora_db

    # CORS
    CORS_ORIGINS: List[str] = [
        "http://localhost",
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
    KN_SIMILARITY_THRESHOLD: float = 0.7
    # A deck (with its subdecks) larger than this cannot be turned into a
    # knowledge network in one go: the KNN pass is quadratic on the SQLite
    # fallback and the resulting graph would not fit in a browser.
    KN_MAX_BUILD_CARDS: int = 5000

    model_config = SettingsConfigDict(
        env_file=(str(ROOT_ENV_PATH), ".env"),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


settings = Settings()