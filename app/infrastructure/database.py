"""
app/infrastructure/database.py
────────────────────────────────
Async SQLAlchemy engine and session factory.

Supports:
* **Dev**  : ``sqlite+aiosqlite:///./agentic_rag.db``
* **Prod** : ``postgresql+asyncpg://user:pass@host:5432/dbname``

Configure via the ``DATABASE_URL`` environment variable.

Usage
-----
    from app.infrastructure.database import get_session, init_db

    async with get_session() as session:
        result = await session.execute(select(Document))
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.core.config import get_settings
from app.infrastructure.logger import logger

# ---------------------------------------------------------------------------
# Declarative base used by all ORM models
# ---------------------------------------------------------------------------


class Base(DeclarativeBase):
    """Shared declarative base for all SQLAlchemy ORM models."""
    pass


# ---------------------------------------------------------------------------
# Engine & session factory (created lazily)
# ---------------------------------------------------------------------------

_engine = None
_session_factory = None


def _get_engine():
    """Return the cached async engine (created on first call)."""
    global _engine
    if _engine is None:
        settings = get_settings()
        _engine = create_async_engine(
            settings.database_url,
            echo=settings.log_level.upper() == "DEBUG",
            future=True,
        )
        logger.info(
            "Database engine created | url={url}",
            url=settings.database_url.split("@")[-1],  # hide credentials
        )
    return _engine


def _get_session_factory():
    """Return the cached async session factory."""
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(
            bind=_get_engine(),
            class_=AsyncSession,
            expire_on_commit=False,
        )
    return _session_factory


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


@asynccontextmanager
async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """Async context manager that yields a scoped :class:`AsyncSession`.

    Usage::

        async with get_session() as session:
            ...
    """
    factory = _get_session_factory()
    session = factory()
    try:
        yield session
        await session.commit()
    except Exception:
        await session.rollback()
        raise
    finally:
        await session.close()


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency that yields an async DB session.

    Usage::

        @router.get("/items")
        async def list_items(session: AsyncSession = Depends(get_db_session)):
            ...
    """
    async with get_session() as session:
        yield session


async def init_db() -> None:
    """Create all tables defined by ORM models.

    Call this during application startup (lifespan hook).
    """
    engine = _get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables created / verified.")


async def close_db() -> None:
    """Dispose the engine connection pool (call on shutdown)."""
    global _engine, _session_factory
    if _engine is not None:
        await _engine.dispose()
        _engine = None
        _session_factory = None
        logger.info("Database engine disposed.")
