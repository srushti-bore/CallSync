"""Database engine and session management for Supabase PostgreSQL (and test DBs)."""

from __future__ import annotations

from collections.abc import Generator
from typing import Any

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from backend.platform.config import Settings, get_settings


def create_db_engine(settings: Settings | None = None, **overrides: Any) -> Engine:
    """Create a SQLAlchemy engine configured safely for PostgreSQL or test SQLite."""
    cfg = settings or get_settings()
    url = overrides.pop("url", cfg.database_url)
    kwargs: dict[str, Any] = {
        "pool_pre_ping": True,
        "future": True,
    }
    if url.startswith("sqlite"):
        kwargs.setdefault("connect_args", {"check_same_thread": False})
    else:
        kwargs["pool_size"] = overrides.pop("pool_size", cfg.db_pool_size)
        kwargs["max_overflow"] = overrides.pop("max_overflow", cfg.db_max_overflow)
        kwargs["pool_timeout"] = overrides.pop("pool_timeout", cfg.db_pool_timeout_seconds)
    kwargs.update(overrides)
    engine = create_engine(url, **kwargs)

    if url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def _enable_sqlite_fks(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Create a non-autocommit SQLAlchemy session factory."""
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db_session(session_factory: sessionmaker[Session]) -> Generator[Session, None, None]:
    """Yield a database session and guarantee clean rollback/close on failure."""
    session = session_factory()
    try:
        yield session
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
