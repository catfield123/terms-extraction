"""Application configuration loaded from environment variables."""

from pydantic import Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict

__all__ = ["Settings"]


class Settings(BaseSettings):
    """Application settings loaded from process environment variables.

    Intended for Docker Compose, Kubernetes (ConfigMap/Secret), CI, etc.
    A local ``.env`` file is not read by this class — use your orchestrator to
    inject env vars (Compose loads ``.env`` into container environment automatically).
    """

    model_config = SettingsConfigDict(
        extra="ignore",
        populate_by_name=True,
    )

    postgres_user: str = Field(default="doc_extractor", alias="POSTGRES_USER")
    postgres_password: str = Field(default="doc_extractor", alias="POSTGRES_PASSWORD")
    postgres_db: str = Field(default="doc_extractor", alias="POSTGRES_DB")
    postgres_host: str = Field(default="postgres", alias="POSTGRES_HOST")
    postgres_port: int = Field(default=5432, alias="POSTGRES_PORT")

    database_url: str | None = Field(default=None, alias="DATABASE_URL")

    postgres_ssl_enabled: bool = Field(default=False, alias="POSTGRES_SSL_ENABLED")
    postgres_ssl_ca_cert: str | None = Field(default=None, alias="POSTGRES_SSL_CA_CERT")
    postgres_ssl_cert: str | None = Field(default=None, alias="POSTGRES_SSL_CERT")
    postgres_ssl_key: str | None = Field(default=None, alias="POSTGRES_SSL_KEY")

    books_dir: str = Field(default="/data/books", alias="BOOKS_DIR")
    vllm_base_url: str = Field(default="http://vllm:8000/v1", alias="VLLM_BASE_URL")
    vllm_model: str = Field(default="Qwen/Qwen3.5-4B", alias="VLLM_MODEL")
    vllm_timeout_sec: float = Field(default=120.0, alias="VLLM_TIMEOUT_SEC")
    vllm_max_retries: int = Field(default=1, alias="VLLM_MAX_RETRIES")
    vllm_max_tokens: int = Field(default=4096, alias="VLLM_MAX_TOKENS")
    vllm_wait_timeout_sec: float = Field(default=600.0, alias="VLLM_WAIT_TIMEOUT_SEC")

    vllm_ssl_enabled: bool = Field(default=False, alias="VLLM_SSL_ENABLED")
    vllm_ssl_ca_cert: str | None = Field(default=None, alias="VLLM_SSL_CA_CERT")
    vllm_ssl_cert: str | None = Field(default=None, alias="VLLM_SSL_CERT")
    vllm_ssl_key: str | None = Field(default=None, alias="VLLM_SSL_KEY")
    vllm_ssl_verify_hostname: bool = Field(default=True, alias="VLLM_SSL_VERIFY_HOSTNAME")

    pdf_dpi: int = Field(default=200, alias="PDF_DPI")

    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    log_dir: str = Field(default="/app/logs", alias="LOG_DIR")
    log_file: str = Field(default="worker.log", alias="LOG_FILE")
    log_max_bytes: int = Field(default=10485760, alias="LOG_MAX_BYTES")
    log_backup_count: int = Field(default=5, alias="LOG_BACKUP_COUNT")

    @computed_field  # type: ignore[prop-decorator]
    @property
    def async_database_url(self) -> str:
        """Async SQLAlchemy URL for the worker (asyncpg).

        Returns:
            PostgreSQL connection URL with asyncpg driver.
        """
        if self.database_url:
            url = self.database_url
            if url.startswith("postgresql://"):
                return url.replace("postgresql://", "postgresql+asyncpg://", 1)
            if url.startswith("postgresql+psycopg2://"):
                return url.replace("postgresql+psycopg2://", "postgresql+asyncpg://", 1)
            return url
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @computed_field  # type: ignore[prop-decorator]
    @property
    def sync_database_url(self) -> str:
        """Sync SQLAlchemy URL for Alembic migrations (psycopg2).

        Returns:
            PostgreSQL connection URL with psycopg2 driver.
        """
        if self.database_url:
            url = self.database_url
            if url.startswith("postgresql+asyncpg://"):
                return url.replace("postgresql+asyncpg://", "postgresql+psycopg2://", 1)
            if url.startswith("postgresql://"):
                return url.replace("postgresql://", "postgresql+psycopg2://", 1)
            return url
        return (
            f"postgresql+psycopg2://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )
