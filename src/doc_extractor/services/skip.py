"""Skip logic for documents and pages."""

from doc_extractor.enums import DocumentStatus

__all__ = ["should_skip_document", "should_skip_page"]


def should_skip_document(filename: str, file_hash: str, status: str, stored_hash: str | None) -> bool:
    """Determine whether a document can be skipped entirely.

    Args:
        filename: PDF file name (unused, kept for API clarity).
        file_hash: Current SHA-256 hash of the PDF file.
        status: Stored document status value.
        stored_hash: Previously stored file hash, if any.

    Returns:
        True if the document is completed and the file hash is unchanged.
    """
    _ = filename
    return status == DocumentStatus.COMPLETED and stored_hash == file_hash


def should_skip_page(processed: bool, page_hash: str, stored_hash: str | None) -> bool:
    """Determine whether a page can be skipped.

    Args:
        processed: Whether the page was previously processed successfully.
        page_hash: Current SHA-256 hash of the rendered page image.
        stored_hash: Previously stored page hash, if any.

    Returns:
        True if the page is processed and the page hash is unchanged.
    """
    return processed and stored_hash == page_hash
