"""Document page repository."""

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from doc_extractor.db.models import DocumentPage

__all__ = ["PageRepository"]


class PageRepository:
    """Data access for document pages."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialize repository with a database session.

        Args:
            session: Active async SQLAlchemy session.
        """
        self._session = session

    async def delete_pages_beyond(self, document_id: int, page_count: int) -> None:
        """Remove page state rows above page_count.

        Args:
            document_id: Document primary key.
            page_count: Last valid 1-based page number.
        """
        await self._session.execute(
            delete(DocumentPage).where(
                DocumentPage.document_id == document_id,
                DocumentPage.page_number > page_count,
            )
        )

    async def get_page(self, document_id: int, page_number: int) -> DocumentPage | None:
        """Fetch page processing state.

        Args:
            document_id: Document primary key.
            page_number: 1-based page number.

        Returns:
            DocumentPage or None if not found.
        """
        result = await self._session.execute(
            select(DocumentPage).where(
                DocumentPage.document_id == document_id,
                DocumentPage.page_number == page_number,
            )
        )
        return result.scalar_one_or_none()

    async def upsert_page_state(
        self,
        document_id: int,
        page_number: int,
        page_hash: str,
        processed: bool,
        content_found: bool,
        error_message: str | None = None,
    ) -> DocumentPage:
        """Create or update page processing metadata.

        Args:
            document_id: Document primary key.
            page_number: 1-based page number.
            page_hash: SHA-256 of rendered page PNG.
            processed: Whether processing completed.
            content_found: Whether terms or abbreviations were found.
            error_message: Optional error message.

        Returns:
            Updated or created DocumentPage row.
        """
        page = await self.get_page(document_id, page_number)
        if page is None:
            page = DocumentPage(
                document_id=document_id,
                page_number=page_number,
                page_hash=page_hash,
                processed=processed,
                content_found=content_found,
                error_message=error_message,
            )
            self._session.add(page)
        else:
            page.page_hash = page_hash
            page.processed = processed
            page.content_found = content_found
            page.error_message = error_message
        await self._session.flush()
        return page
