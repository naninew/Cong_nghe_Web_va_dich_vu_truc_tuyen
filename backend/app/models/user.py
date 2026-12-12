"""
User SQLAlchemy ORM Model.
"""

import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, Date, DateTime, Integer, String

from ..db.session import Base


def _utc_now() -> datetime:
    """Return current naive UTC timestamp for SQLite/PostgreSQL compatibility."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    username = Column(String(50), unique=True, index=True, nullable=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=True)
    google_id = Column(String(255), unique=True, index=True, nullable=True)

    display_name = Column(String(255), nullable=False)
    avatar_url = Column(String(1024), nullable=True)
    role = Column(String(50), nullable=False, default="user")

    xp = Column(Integer, nullable=False, default=0)
    streak_days = Column(Integer, nullable=False, default=0)
    daily_goal = Column(Integer, nullable=False, default=50)
    last_study_date = Column(Date, nullable=True)

    created_at = Column(DateTime, nullable=False, default=_utc_now)
    updated_at = Column(DateTime, nullable=False, default=_utc_now, onupdate=_utc_now)