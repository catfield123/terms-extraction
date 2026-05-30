"""Document repository."""

from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from doc_extractor.db.models import Document
from doc_extractor.enums import DocumentStatus, transition_status

__all__ = ["DocumentRepository"]


class DocumentRepository:
    """Data access for documents."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialize repository with a database session.

        Args:
            session: Active async SQLAlchemy session.
        """
        self._session = session

    async def get_by_filename(self, filename: str) -> Document | None:
        """Fetch a document by file name.

        Args:
            filename: PDF file name.

        Returns:
            Document instance or None if not found.
        """
        result = await self._session.execute(select(Document).where(Document.filename == filename))
        return result.scalar_one_or_none()

    async def create_or_update_for_processing(
        self,
        filename: str,
        file_hash: str,
        page_count: int,
    ) -> Document:
        """Create a new document or reset an existing one for processing.

        Args:
            filename: PDF file name.
            file_hash: SHA-256 hash of the PDF.
            page_count: Total number of pages.

        Returns:
            Document row ready for processing.
        """
        document = await self.get_by_filename(filename)
        if document is None:
            document = Document(
                filename=filename,
                file_hash=file_hash,
                status=DocumentStatus.PROCESSING,
                page_count=page_count,
            )
            self._session.add(document)
            await self._session.flush()
            return document

        document.file_hash = file_hash
        document.page_count = page_count
        document.error_message = None
        document.completed_at = None
        transition_status(DocumentStatus(document.status), DocumentStatus.PROCESSING)
        document.status = DocumentStatus.PROCESSING
        await self._session.flush()
        return document

    async def set_status(
        self,
        document_id: int,
        status: DocumentStatus,
        error_message: str | None = None,
    ) -> None:
        """Update document status.

        Args:
            document_id: Document primary key.
            status: New status value.
            error_message: Optional error message when failed.
        """
        document = await self._session.get(Document, document_id)
        if document is None:
            return
        transition_status(DocumentStatus(document.status), status)
        document.status = status
        document.error_message = error_message
        if status == DocumentStatus.COMPLETED:
            document.completed_at = datetime.now(tz=UTC)
        await self._session.flush()

    async def recover_stale_processing(self) -> int:
        """Reset documents stuck in processing state to pending.

        Returns:
            Number of documents updated.
        """
        result = await self._session.execute(
            update(Document)
            .where(Document.status == DocumentStatus.PROCESSING)
            .values(status=DocumentStatus.PENDING, error_message=None)
        )
        return result.rowcount or 0
