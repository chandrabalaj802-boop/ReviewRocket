"""SQLAlchemy database setup for Supabase Postgres (no SQLite)."""

import logging
from typing import Generator
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker, Session

from app.config import get_config

logger = logging.getLogger(__name__)

Base = declarative_base()

_engine = None
_SessionLocal = None


def _build_engine():
    """Create and validate the Postgres SQLAlchemy engine."""
    config = get_config()
    if not config.is_postgres_configured():
        raise RuntimeError(
            "DATABASE_URL must be set to a valid Supabase PostgreSQL connection string "
            "(postgresql://...). SQLite is intentionally disabled."
        )

    # pool_pre_ping prevents stale connection drops with Supabase pooler
    return create_engine(
        config.database_url,
        pool_pre_ping=True,
        pool_recycle=300,
        pool_size=5,
        max_overflow=10,
        future=True,
    )


def get_engine():
    """Lazily initialize and return the SQLAlchemy engine."""
    global _engine, _SessionLocal
    if _engine is None:
        _engine = _build_engine()
        _SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=_engine, future=True)
    return _engine


def get_session_factory():
    """Return the configured sessionmaker, initializing the engine if needed."""
    global _SessionLocal
    if _SessionLocal is None:
        get_engine()
    return _SessionLocal


def init_db() -> None:
    """Create database tables on startup if Postgres is configured."""
    # Import models so Base.metadata knows about all tables before create_all
    from app.models import models  # noqa: F401

    engine = get_engine()
    Base.metadata.create_all(bind=engine)
    logger.info("Database tables verified/created successfully.")


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a database session per request."""
    session_factory = get_session_factory()
    db = session_factory()
    try:
        yield db
    finally:
        db.close()
