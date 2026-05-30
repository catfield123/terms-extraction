"""TLS/SSL helpers for PostgreSQL and vLLM HTTP clients."""

from __future__ import annotations

import ssl
from pathlib import Path
from typing import Any

import httpx

from doc_extractor.config import Settings

__all__ = [
    "close_vllm_http_client",
    "create_vllm_http_client",
    "postgres_async_connect_args",
    "postgres_sync_connect_args",
]


class SslConfigurationError(ValueError):
    """Raised when SSL is enabled but certificate paths are invalid."""


def _resolve_path(path: str | None) -> Path | None:
    """Resolve an optional filesystem path.

    Args:
        path: Raw path string from settings.

    Returns:
        Resolved path or None if not configured.
    """
    if path is None or path.strip() == "":
        return None
    return Path(path).expanduser().resolve()


def _require_file(path: Path | None, label: str, *, required: bool) -> Path | None:
    """Validate that a certificate file exists when required.

    Args:
        path: Resolved path to the file.
        label: Human-readable setting name for error messages.
        required: Whether the file must be present.

    Returns:
        The path if valid or None when not required and missing.

    Raises:
        SslConfigurationError: If a required file is missing or not a regular file.
    """
    if path is None:
        if required:
            msg = f"{label} is required when SSL is enabled"
            raise SslConfigurationError(msg)
        return None
    if not path.is_file():
        msg = f"{label} file not found: {path}"
        raise SslConfigurationError(msg)
    return path


def _build_ssl_context(
    *,
    ca_cert: Path | None,
    client_cert: Path | None,
    client_key: Path | None,
    verify_hostname: bool,
) -> ssl.SSLContext:
    """Build an SSL context for TLS connections.

    Args:
        ca_cert: CA bundle for server verification.
        client_cert: Client certificate for mutual TLS.
        client_key: Client private key for mutual TLS.
        verify_hostname: Whether to verify the server hostname.

    Returns:
        Configured SSL context.
    """
    if ca_cert is not None:
        context = ssl.create_default_context(cafile=str(ca_cert))
    else:
        context = ssl.create_default_context()
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE

    if not verify_hostname:
        context.check_hostname = False

    if client_cert is not None and client_key is not None:
        context.load_cert_chain(certfile=str(client_cert), keyfile=str(client_key))

    return context


def _postgres_ssl_paths(settings: Settings) -> tuple[Path | None, Path | None, Path | None]:
    """Resolve and validate PostgreSQL SSL certificate paths.

    Args:
        settings: Application settings.

    Returns:
        Tuple of (ca_cert, client_cert, client_key) paths.
    """
    ca = _require_file(_resolve_path(settings.postgres_ssl_ca_cert), "POSTGRES_SSL_CA_CERT", required=False)
    cert = _require_file(_resolve_path(settings.postgres_ssl_cert), "POSTGRES_SSL_CERT", required=False)
    key = _require_file(_resolve_path(settings.postgres_ssl_key), "POSTGRES_SSL_KEY", required=False)

    if (cert is None) ^ (key is None):
        msg = "POSTGRES_SSL_CERT and POSTGRES_SSL_KEY must both be set for client certificate auth"
        raise SslConfigurationError(msg)

    return ca, cert, key


def postgres_async_connect_args(settings: Settings) -> dict[str, Any]:
    """Build asyncpg connect_args for SQLAlchemy async engine.

    Args:
        settings: Application settings.

    Returns:
        connect_args dict (empty when SSL is disabled).
    """
    if not settings.postgres_ssl_enabled:
        return {}

    ca, cert, key = _postgres_ssl_paths(settings)
    ssl_context = _build_ssl_context(
        ca_cert=ca,
        client_cert=cert,
        client_key=key,
        verify_hostname=ca is not None,
    )
    return {"ssl": ssl_context}


def postgres_sync_connect_args(settings: Settings) -> dict[str, Any]:
    """Build psycopg2 connect_args for Alembic / sync engines.

    Args:
        settings: Application settings.

    Returns:
        connect_args dict (empty when SSL is disabled).
    """
    if not settings.postgres_ssl_enabled:
        return {}

    ca, cert, key = _postgres_ssl_paths(settings)
    connect_args: dict[str, Any] = {"sslmode": "verify-full" if ca is not None else "require"}

    if ca is not None:
        connect_args["sslrootcert"] = str(ca)
    if cert is not None and key is not None:
        connect_args["sslcert"] = str(cert)
        connect_args["sslkey"] = str(key)

    return connect_args


def _vllm_ssl_paths(settings: Settings) -> tuple[Path | None, Path | None, Path | None]:
    """Resolve and validate vLLM SSL certificate paths.

    Args:
        settings: Application settings.

    Returns:
        Tuple of (ca_cert, client_cert, client_key) paths.
    """
    ca = _require_file(_resolve_path(settings.vllm_ssl_ca_cert), "VLLM_SSL_CA_CERT", required=False)
    cert = _require_file(_resolve_path(settings.vllm_ssl_cert), "VLLM_SSL_CERT", required=False)
    key = _require_file(_resolve_path(settings.vllm_ssl_key), "VLLM_SSL_KEY", required=False)

    if (cert is None) ^ (key is None):
        msg = "VLLM_SSL_CERT and VLLM_SSL_KEY must both be set for client certificate auth"
        raise SslConfigurationError(msg)

    return ca, cert, key


def create_vllm_http_client(settings: Settings) -> httpx.AsyncClient | None:
    """Create an httpx client with TLS settings for vLLM when enabled.

    Args:
        settings: Application settings.

    Returns:
        Configured async HTTP client, or None when SSL is disabled.
    """
    if not settings.vllm_ssl_enabled:
        return None

    ca, cert, key = _vllm_ssl_paths(settings)
    ssl_context = _build_ssl_context(
        ca_cert=ca,
        client_cert=cert,
        client_key=key,
        verify_hostname=settings.vllm_ssl_verify_hostname and ca is not None,
    )
    return httpx.AsyncClient(verify=ssl_context, timeout=settings.vllm_timeout_sec)


async def close_vllm_http_client(client: httpx.AsyncClient | None) -> None:
    """Close a dedicated vLLM HTTP client if one was created.

    Args:
        client: Client returned by create_vllm_http_client, or None.
    """
    if client is not None:
        await client.aclose()
