"""Worker entrypoint and dependency wiring."""

import asyncio
import logging
import sys
import time

import httpx

from doc_extractor.dependencies import (
    get_inference_client,
    get_session_factory,
    get_settings,
    get_vllm_http_client,
    shutdown_dependencies,
)
from doc_extractor.logging_setup import setup_logging
from doc_extractor.prompts import PROMPT_VERSION
from doc_extractor.services.pipeline import Pipeline

__all__ = ["main", "wait_for_vllm"]


logger = logging.getLogger(__name__)


async def wait_for_vllm(
    base_url: str,
    timeout_sec: float,
    http_client: httpx.AsyncClient | None = None,
) -> None:
    """Wait until the vLLM health endpoint responds successfully.

    Args:
        base_url: OpenAI-compatible API base URL (e.g. http://vllm:8000/v1).
        timeout_sec: Maximum seconds to wait.
        http_client: Optional httpx client (defaults to ``get_vllm_http_client()``).

    Raises:
        TimeoutError: If vLLM does not become ready within the timeout.
    """
    client = http_client if http_client is not None else get_vllm_http_client()
    health_url = base_url.rstrip("/").removesuffix("/v1") + "/health"
    deadline = time.monotonic() + timeout_sec
    while time.monotonic() < deadline:
        try:
            if client is not None:
                response = await client.get(health_url, timeout=5.0)
            else:
                async with httpx.AsyncClient(timeout=5.0) as ephemeral:
                    response = await ephemeral.get(health_url)
            if response.status_code == 200:
                logger.info("vLLM is ready at %s", health_url)
                return
        except httpx.HTTPError:
            pass
        await asyncio.sleep(5.0)
    msg = f"vLLM not ready after {timeout_sec}s at {health_url}"
    raise TimeoutError(msg)


async def main() -> int:
    """Run the document extraction worker once.

    Returns:
        Process exit code (0 on success, 1 on failure).
    """
    settings = get_settings()
    setup_logging(settings)
    logger.info(
        "Starting document extractor worker (prompt_version=%s, postgres_ssl=%s, vllm_ssl=%s)",
        PROMPT_VERSION,
        settings.postgres_ssl_enabled,
        settings.vllm_ssl_enabled,
    )

    try:
        try:
            await wait_for_vllm(settings.vllm_base_url, settings.vllm_wait_timeout_sec)
        except TimeoutError as exc:
            logger.error("%s", exc)
            return 1

        pipeline = Pipeline(
            get_settings(),
            get_session_factory(),
            get_inference_client(),
        )
        stats = await pipeline.run()
        logger.info(
            "Worker completed: documents=%d processed=%d skipped=%d failed=%d",
            stats.documents_total,
            stats.documents_processed,
            stats.documents_skipped,
            stats.documents_failed,
        )
        return 0 if stats.documents_failed == 0 else 1
    except Exception:
        logger.exception("Worker failed with unhandled error")
        return 1
    finally:
        await shutdown_dependencies()


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
