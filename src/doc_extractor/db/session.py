"""Async SQLAlchemy session helpers."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

__all__ = ["session_scope"]


@asynccontextmanager
async def session_scope(
    session_factory: async_sessionmaker[AsyncSession],
) -> AsyncIterator[AsyncSession]:
    """Yield an async database session.

    Args:
        session_factory: SQLAlchemy async session factory.

    Yields:
        Open async session that is closed on exit.
    """
    async with session_factory() as session:
        yield session
