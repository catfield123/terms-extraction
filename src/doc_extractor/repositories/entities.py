"""Terms and abbreviations repository."""

from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from doc_extractor.db.models import Abbreviation, Term
from doc_extractor.schemas.extraction import PageExtractionResult

__all__ = ["EntityRepository"]


class EntityRepository:
    """Data access for extracted terms and abbreviations."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialize repository with a database session.

        Args:
            session: Active async SQLAlchemy session.
        """
        self._session = session

    async def delete_entities_beyond(self, document_id: int, page_count: int) -> None:
        """Remove terms and abbreviations for pages above page_count.

        Args:
            document_id: Document primary key.
            page_count: Last valid 1-based page number.
        """
        await self._session.execute(
            delete(Term).where(
                Term.document_id == document_id,
                Term.page_number > page_count,
            )
        )
        await self._session.execute(
            delete(Abbreviation).where(
                Abbreviation.document_id == document_id,
                Abbreviation.page_number > page_count,
            )
        )

    async def delete_page_entities(self, document_id: int, page_number: int) -> None:
        """Remove all terms and abbreviations for a page.

        Args:
            document_id: Document primary key.
            page_number: 1-based page number.
        """
        await self._session.execute(
            delete(Term).where(
                Term.document_id == document_id,
                Term.page_number == page_number,
            )
        )
        await self._session.execute(
            delete(Abbreviation).where(
                Abbreviation.document_id == document_id,
                Abbreviation.page_number == page_number,
            )
        )

    async def replace_page_entities(
        self,
        document_id: int,
        page_number: int,
        result: PageExtractionResult,
    ) -> tuple[int, int]:
        """Replace extracted entities for a page with new results.

        Args:
            document_id: Document primary key.
            page_number: 1-based page number.
            result: Validated extraction result.

        Returns:
            Tuple of (abbreviations_count, terms_count) saved.
        """
        await self.delete_page_entities(document_id, page_number)

        abbr_count = 0
        term_count = 0

        if result.content_found:
            for abbr_item in result.abbreviations:
                abbr_stmt = (
                    insert(Abbreviation)
                    .values(
                        document_id=document_id,
                        abbreviation=abbr_item.abbreviation,
                        expansion=abbr_item.expansion,
                        page_number=page_number,
                    )
                    .on_conflict_do_update(
                        index_elements=["document_id", "abbreviation"],
                        set_={
                            "expansion": abbr_item.expansion,
                            "page_number": page_number,
                        },
                    )
                )
                await self._session.execute(abbr_stmt)
                abbr_count += 1

            for term_item in result.terms:
                term_stmt = (
                    insert(Term)
                    .values(
                        document_id=document_id,
                        term=term_item.term,
                        definition=term_item.definition,
                        item_number=term_item.item_number,
                        page_number=page_number,
                    )
                    .on_conflict_do_update(
                        index_elements=["document_id", "term", "item_number"],
                        set_={
                            "definition": term_item.definition,
                            "page_number": page_number,
                        },
                    )
                )
                await self._session.execute(term_stmt)
                term_count += 1

        return abbr_count, term_count
