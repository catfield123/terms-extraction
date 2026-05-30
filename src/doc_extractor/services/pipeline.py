"""Document-level processing pipeline."""

import asyncio
import logging
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from doc_extractor.config import Settings
from doc_extractor.enums import DocumentStatus
from doc_extractor.protocols import InferenceClient
from doc_extractor.repositories.document import DocumentRepository
from doc_extractor.repositories.entities import EntityRepository
from doc_extractor.repositories.page import PageRepository
from doc_extractor.services.hashing import hash_file
from doc_extractor.services.page_processor import PageProcessor
from doc_extractor.services.pdf import page_png_hash, render_pdf_pages
from doc_extractor.services.skip import should_skip_document, should_skip_page
from doc_extractor.types import PageContext, ProcessingStats

__all__ = ["Pipeline", "discover_pdf_paths"]


logger = logging.getLogger(__name__)


def discover_pdf_paths(books_dir: str) -> list[Path]:
    """Find all PDF files in the books directory.

    Args:
        books_dir: Root directory containing PDF files.

    Returns:
        Sorted list of PDF file paths.
    """
    root = Path(books_dir)
    if not root.is_dir():
        return []
    return sorted(path for path in root.iterdir() if path.is_file() and path.suffix.lower() == ".pdf")


class Pipeline:
    """Orchestrates PDF discovery and per-document page processing."""

    def __init__(
        self,
        settings: Settings,
        session_factory: async_sessionmaker[AsyncSession],
        inference_client: InferenceClient,
    ) -> None:
        """Initialize the pipeline.

        Args:
            settings: Application settings.
            session_factory: Async SQLAlchemy session factory.
            inference_client: Vision-language inference backend.
        """
        self._settings = settings
        self._session_factory = session_factory
        self._inference_client = inference_client
        self._page_processor = PageProcessor(session_factory, inference_client)

    async def run(self) -> ProcessingStats:
        """Execute one full processing run over all PDFs in books_dir.

        Returns:
            Aggregated processing statistics.
        """
        stats = ProcessingStats()
        pdf_paths = discover_pdf_paths(self._settings.books_dir)
        stats.pdf_paths = pdf_paths
        stats.documents_total = len(pdf_paths)
        logger.info("Found %d PDF file(s) in %s", len(pdf_paths), self._settings.books_dir)

        async with self._session_factory() as session, session.begin():
            doc_repo = DocumentRepository(session)
            recovered = await doc_repo.recover_stale_processing()
            if recovered:
                logger.info("Recovered %d document(s) stuck in processing", recovered)

        for pdf_path in pdf_paths:
            await self._process_document(pdf_path, stats)

        logger.info(
            "Run finished: processed=%d skipped=%d failed=%d pages_processed=%d pages_skipped=%d",
            stats.documents_processed,
            stats.documents_skipped,
            stats.documents_failed,
            stats.pages_processed,
            stats.pages_skipped,
        )
        return stats

    async def _process_document(self, pdf_path: Path, stats: ProcessingStats) -> None:
        """Process a single PDF document.

        Args:
            pdf_path: Path to the PDF file.
            stats: Mutable processing statistics.
        """
        filename = pdf_path.name
        file_hash = await asyncio.to_thread(hash_file, str(pdf_path))

        async with self._session_factory() as session:
            doc_repo = DocumentRepository(session)
            existing = await doc_repo.get_by_filename(filename)
            if existing is not None and should_skip_document(
                filename,
                file_hash,
                existing.status,
                existing.file_hash,
            ):
                logger.info("Skipping completed document: %s", filename)
                stats.documents_skipped += 1
                return

        logger.info("Rendering PDF: %s", filename)
        page_images = await asyncio.to_thread(
            render_pdf_pages,
            str(pdf_path),
            self._settings.pdf_dpi,
        )

        async with self._session_factory() as session, session.begin():
            doc_repo = DocumentRepository(session)
            page_repo = PageRepository(session)
            entity_repo = EntityRepository(session)
            document = await doc_repo.create_or_update_for_processing(
                filename=filename,
                file_hash=file_hash,
                page_count=len(page_images),
            )
            document_id = document.id
            await entity_repo.delete_entities_beyond(document_id, len(page_images))
            await page_repo.delete_pages_beyond(document_id, len(page_images))

        page_failed = False
        total_abbr = 0
        total_terms = 0
        pages_done = 0
        pages_skipped = 0

        for index, image_png in enumerate(page_images, start=1):
            page_hash = page_png_hash(image_png)

            async with self._session_factory() as session:
                page_repo = PageRepository(session)
                stored_page = await page_repo.get_page(document_id, index)

            if stored_page is not None and should_skip_page(
                stored_page.processed,
                page_hash,
                stored_page.page_hash,
            ):
                logger.info("Skipping cached page %d/%d of %s", index, len(page_images), filename)
                stats.pages_skipped += 1
                pages_skipped += 1
                continue

            context = PageContext(
                document_id=document_id,
                filename=filename,
                page_number=index,
                page_count=len(page_images),
                page_hash=page_hash,
                image_png=image_png,
            )
            try:
                abbr_count, term_count = await self._page_processor.process_page(context)
                total_abbr += abbr_count
                total_terms += term_count
                pages_done += 1
                stats.pages_processed += 1
                stats.abbreviations_saved += abbr_count
                stats.terms_saved += term_count
            except Exception as exc:
                page_failed = True
                stats.pages_failed += 1
                logger.error(
                    "Page %d/%d failed for %s: %s",
                    index,
                    len(page_images),
                    filename,
                    exc,
                    exc_info=True,
                )
                await self._page_processor.mark_page_failed(context, str(exc))

        async with self._session_factory() as session, session.begin():
            doc_repo = DocumentRepository(session)
            if page_failed:
                await doc_repo.set_status(
                    document_id,
                    DocumentStatus.FAILED,
                    error_message="One or more pages failed processing",
                )
                stats.documents_failed += 1
            else:
                await doc_repo.set_status(document_id, DocumentStatus.COMPLETED)
                stats.documents_processed += 1

        logger.info(
            "Document %s done: pages_processed=%d pages_skipped=%d abbreviations=%d terms=%d",
            filename,
            pages_done,
            pages_skipped,
            total_abbr,
            total_terms,
        )
