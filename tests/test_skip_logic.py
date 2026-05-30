"""Tests for document and page skip logic."""

from doc_extractor.enums import DocumentStatus
from doc_extractor.services.skip import should_skip_document, should_skip_page


def test_should_skip_document_when_completed_and_hash_matches() -> None:
    """Completed document with unchanged hash is skipped."""
    assert should_skip_document(
        "doc.pdf",
        "abc123",
        DocumentStatus.COMPLETED,
        "abc123",
    )


def test_should_not_skip_document_when_hash_changed() -> None:
    """Completed document with new hash is not skipped."""
    assert not should_skip_document(
        "doc.pdf",
        "new_hash",
        DocumentStatus.COMPLETED,
        "old_hash",
    )


def test_should_not_skip_document_when_not_completed() -> None:
    """Non-completed document is not skipped."""
    assert not should_skip_document(
        "doc.pdf",
        "abc123",
        DocumentStatus.PROCESSING,
        "abc123",
    )


def test_should_skip_page_when_processed_and_hash_matches() -> None:
    """Processed page with unchanged hash is skipped."""
    assert should_skip_page(True, "page_hash", "page_hash")


def test_should_not_skip_page_when_hash_changed() -> None:
    """Processed page with new hash is not skipped."""
    assert not should_skip_page(True, "new_hash", "old_hash")


def test_should_not_skip_page_when_not_processed() -> None:
    """Unprocessed page is not skipped."""
    assert not should_skip_page(False, "page_hash", "page_hash")
