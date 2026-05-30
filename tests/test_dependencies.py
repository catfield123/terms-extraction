"""Tests for cached dependency providers."""

from doc_extractor.dependencies import (
    clear_dependency_caches,
    get_db_engine,
    get_inference_client,
    get_session_factory,
    get_settings,
    get_vllm_http_client,
)


def test_dependency_providers_return_singletons() -> None:
    """Cached getters return the same instance on repeated calls."""
    clear_dependency_caches()
    assert get_settings() is get_settings()
    assert get_db_engine() is get_db_engine()
    assert get_session_factory() is get_session_factory()
    assert get_vllm_http_client() is get_vllm_http_client()
    assert get_inference_client() is get_inference_client()
    clear_dependency_caches()
