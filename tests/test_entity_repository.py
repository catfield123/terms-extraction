"""Tests for entity repository delete behavior."""

from unittest.mock import AsyncMock

import pytest

from doc_extractor.repositories.entities import EntityRepository


@pytest.mark.asyncio
async def test_delete_page_entities_executes_delete_statements() -> None:
    """delete_page_entities runs delete for terms and abbreviations."""
    session = AsyncMock()
    session.execute = AsyncMock()
    repo = EntityRepository(session)

    await repo.delete_page_entities(document_id=1, page_number=2)

    assert session.execute.await_count == 2
