"""Cached application dependencies (singleton providers)."""

from __future__ import annotations

from functools import lru_cache

import httpx
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from doc_extractor.config import Settings
from doc_extractor.services.inference import VllmInferenceClient
from doc_extractor.ssl_utils import close_vllm_http_client, create_vllm_http_client, postgres_async_connect_args

__all__ = [
    "clear_dependency_caches",
    "get_db_engine",
    "get_inference_client",
    "get_session_factory",
    "get_settings",
    "get_vllm_http_client",
    "shutdown_dependencies",
]


@lru_cache
def get_settings() -> Settings:
    """Return application settings (singleton).

    Returns:
        Settings loaded from process environment variables.
    """
    return Settings()


@lru_cache
def get_db_engine() -> AsyncEngine:
    """Return the async SQLAlchemy engine (singleton).

    Returns:
        Shared async engine with connection pooling.
    """
    settings = get_settings()
    return create_async_engine(
        settings.async_database_url,
        echo=False,
        pool_pre_ping=True,
        connect_args=postgres_async_connect_args(settings),
    )


@lru_cache
def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """Return the async session factory (singleton).

    Returns:
        Session factory bound to the shared engine.
    """
    return async_sessionmaker(get_db_engine(), expire_on_commit=False, class_=AsyncSession)


@lru_cache
def get_vllm_http_client() -> httpx.AsyncClient | None:
    """Return the shared httpx client for vLLM, or None when TLS client is not used.

    Returns:
        Cached httpx async client when ``VLLM_SSL_ENABLED`` is true, else None.
    """
    return create_vllm_http_client(get_settings())


@lru_cache
def get_inference_client() -> VllmInferenceClient:
    """Return the vLLM inference client (singleton).

    Returns:
        Shared inference client using the shared HTTP client when configured.
    """
    return VllmInferenceClient(
        get_settings(),
        http_client=get_vllm_http_client(),
    )


def clear_dependency_caches() -> None:
    """Clear all cached dependency providers (use in tests)."""
    get_inference_client.cache_clear()
    get_vllm_http_client.cache_clear()
    get_session_factory.cache_clear()
    get_db_engine.cache_clear()
    get_settings.cache_clear()


async def shutdown_dependencies() -> None:
    """Dispose shared clients and clear dependency caches."""
    if get_db_engine.cache_info().currsize:
        await get_db_engine().dispose()

    if get_vllm_http_client.cache_info().currsize:
        await close_vllm_http_client(get_vllm_http_client())

    clear_dependency_caches()
