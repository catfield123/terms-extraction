"""Tests for document status transitions."""

import pytest

from doc_extractor.enums import DocumentStatus, InvalidStatusTransitionError, transition_status


def test_pending_to_processing_allowed() -> None:
    """Pending documents can enter processing."""
    assert transition_status(DocumentStatus.PENDING, DocumentStatus.PROCESSING) == DocumentStatus.PROCESSING


def test_processing_to_completed_allowed() -> None:
    """Processing documents can complete."""
    assert transition_status(DocumentStatus.PROCESSING, DocumentStatus.COMPLETED) == DocumentStatus.COMPLETED


def test_completed_to_pending_not_allowed() -> None:
    """Completed documents cannot go directly to pending."""
    with pytest.raises(InvalidStatusTransitionError):
        transition_status(DocumentStatus.COMPLETED, DocumentStatus.PENDING)


def test_failed_to_processing_allowed() -> None:
    """Failed documents can re-enter processing."""
    assert transition_status(DocumentStatus.FAILED, DocumentStatus.PROCESSING) == DocumentStatus.PROCESSING
