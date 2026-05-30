"""Single-page processing: inference then persist."""

import logging
from logging import LoggerAdapter

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from doc_extractor.protocols import InferenceClient
from doc_extractor.repositories.entities import EntityRepository
from doc_extractor.repositories.page import PageRepository
from doc_extractor.schemas.extraction import PageExtractionResult
from doc_extractor.types import PageContext

__all__ = ["PageProcessor"]


class PageProcessor:
    """Processes one PDF page: extract via VLM, then persist in a DB transaction."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        inference_client: InferenceClient,
    ) -> None:
        """Initialize the page processor.

        Args:
            session_factory: Async SQLAlchemy session factory.
            inference_client: Vision-language inference backend.
        """
        self._session_factory = session_factory
        self._inference_client = inference_client

    async def process_page(self, context: PageContext) -> tuple[int, int]:
        """Run inference and persist results for one page.

        Args:
            context: Page processing context.

        Returns:
            Tuple of (abbreviations_saved, terms_saved).

        Raises:
            ExtractionParseError: If model output cannot be parsed after retries.
            InferenceTimeoutError: If inference times out.
        """
        base_logger = logging.getLogger(__name__)
        logger = LoggerAdapter(
            base_logger,
            {"document": context.filename, "page": context.page_number},
        )
        logger.info(
            "Processing page %d/%d",
            context.page_number,
            context.page_count,
        )

        result: PageExtractionResult = await self._inference_client.extract_page(context.image_png)

        async with self._session_factory() as session, session.begin():
            entity_repo = EntityRepository(session)
            page_repo = PageRepository(session)
            abbr_count, term_count = await entity_repo.replace_page_entities(
                context.document_id,
                context.page_number,
                result,
            )
            await page_repo.upsert_page_state(
                document_id=context.document_id,
                page_number=context.page_number,
                page_hash=context.page_hash,
                processed=True,
                content_found=result.content_found,
                error_message=None,
            )

        logger.info(
            "Page done: content_found=%s abbreviations=%d terms=%d",
            result.content_found,
            abbr_count,
            term_count,
        )
        return abbr_count, term_count

    async def mark_page_failed(self, context: PageContext, error_message: str) -> None:
        """Record a page processing failure without raising.

        Args:
            context: Page processing context.
            error_message: Error description to store.
        """
        async with self._session_factory() as session, session.begin():
            page_repo = PageRepository(session)
            await page_repo.upsert_page_state(
                document_id=context.document_id,
                page_number=context.page_number,
                page_hash=context.page_hash,
                processed=False,
                content_found=False,
                error_message=error_message,
            )
