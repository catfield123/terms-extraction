"""Tests for TLS/SSL configuration helpers."""

import ssl
from pathlib import Path

import pytest

from doc_extractor.config import Settings
from doc_extractor.ssl_utils import (
    SslConfigurationError,
    create_vllm_http_client,
    postgres_async_connect_args,
    postgres_sync_connect_args,
)


def test_postgres_ssl_disabled_returns_empty_connect_args() -> None:
    """When SSL is off, no connect_args are passed to the driver."""
    settings = Settings(postgres_ssl_enabled=False)
    assert postgres_async_connect_args(settings) == {}
    assert postgres_sync_connect_args(settings) == {}


def test_vllm_ssl_disabled_returns_no_http_client() -> None:
    """When vLLM SSL is off, the default httpx client is used."""
    settings = Settings(vllm_ssl_enabled=False)
    assert create_vllm_http_client(settings) is None


def test_postgres_ssl_enabled_builds_context_with_ca(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """CA certificate enables server verification for asyncpg."""
    ca_file = tmp_path / "ca.pem"
    ca_file.write_text("dummy", encoding="utf-8")

    def fake_create_default_context(*, cafile: str | None = None) -> ssl.SSLContext:
        assert cafile == str(ca_file.resolve())
        return ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)

    monkeypatch.setattr(ssl, "create_default_context", fake_create_default_context)

    settings = Settings(
        postgres_ssl_enabled=True,
        postgres_ssl_ca_cert=str(ca_file),
    )
    connect_args = postgres_async_connect_args(settings)
    assert "ssl" in connect_args
    assert isinstance(connect_args["ssl"], ssl.SSLContext)


def test_postgres_sync_ssl_enabled_uses_verify_mode_with_ca(tmp_path: Path) -> None:
    """psycopg2 connect_args use verify-full when CA is provided."""
    ca_file = tmp_path / "ca.pem"
    ca_file.write_text("dummy", encoding="utf-8")

    settings = Settings(
        postgres_ssl_enabled=True,
        postgres_ssl_ca_cert=str(ca_file),
    )
    connect_args = postgres_sync_connect_args(settings)
    assert connect_args["sslmode"] == "verify-full"
    assert connect_args["sslrootcert"] == str(ca_file.resolve())


def test_postgres_ssl_enabled_without_ca_uses_require_mode() -> None:
    """Without CA, connections encrypt but do not verify the server cert."""
    settings = Settings(postgres_ssl_enabled=True)
    connect_args = postgres_sync_connect_args(settings)
    assert connect_args["sslmode"] == "require"


def test_postgres_ssl_client_cert_requires_key(tmp_path: Path) -> None:
    """Client certificate and key must be provided together."""
    cert_file = tmp_path / "client.crt"
    cert_file.write_text("cert", encoding="utf-8")

    settings = Settings(
        postgres_ssl_enabled=True,
        postgres_ssl_cert=str(cert_file),
    )
    with pytest.raises(SslConfigurationError, match="POSTGRES_SSL_KEY"):
        postgres_async_connect_args(settings)


def test_postgres_ssl_missing_file_raises(tmp_path: Path) -> None:
    """Missing certificate path raises a clear configuration error."""
    settings = Settings(
        postgres_ssl_enabled=True,
        postgres_ssl_ca_cert=str(tmp_path / "missing.pem"),
    )
    with pytest.raises(SslConfigurationError, match="not found"):
        postgres_async_connect_args(settings)
