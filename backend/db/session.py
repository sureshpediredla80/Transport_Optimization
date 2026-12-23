"""SQLAlchemy 2.0 SQLite session & engine management (WAL + FK enforcement)."""

from __future__ import annotations

import threading
from collections.abc import Generator
from typing import Any

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from core.config import get_settings


class Base(DeclarativeBase):
    """Shared declarative base for all ORM models."""


def _configure_sqlite_pragmas(dbapi_conn: Any, _connection_record: Any) -> None:
    cursor = dbapi_conn.cursor()
    cursor.execute("PRAGMA foreign_keys = ON;")
    cursor.execute("PRAGMA journal_mode = WAL;")
    cursor.execute("PRAGMA synchronous = NORMAL;")
    cursor.close()


_settings = get_settings()
_settings.resolved_db_path.parent.mkdir(parents=True, exist_ok=True)

engine: Engine = create_engine(
    _settings.sqlite_url,
    connect_args={"check_same_thread": False},
    pool_pre_ping=True,
    future=True,
)
event.listen(engine, "connect", _configure_sqlite_pragmas)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
    class_=Session,
)


_DB_INIT_LOCK = threading.Lock()
_DB_INITIALIZED = False


def init_db(target_engine: Engine | None = None) -> None:
    """Create all database tables if they do not exist."""
    from backend.db import schema  # noqa: F401 — ensure models register on Base.metadata

    eng = target_engine or engine
    Base.metadata.create_all(bind=eng)


def ensure_db_seeded() -> None:
    """Idempotent init+seed guard for serverless runtimes that skip ASGI lifespan."""
    global _DB_INITIALIZED
    if _DB_INITIALIZED:
        return
    with _DB_INIT_LOCK:
        if _DB_INITIALIZED:
            return
        init_db()
        if _settings.auto_seed:
            from backend.db.seed import seed_if_empty

            with SessionLocal() as db:
                seed_if_empty(db)
        _DB_INITIALIZED = True


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped SQLAlchemy session."""
    ensure_db_seeded()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
