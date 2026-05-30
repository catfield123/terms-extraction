"""Document processing status enum and transition rules."""

from enum import StrEnum

__all__ = ["DocumentStatus", "InvalidStatusTransitionError", "transition_status"]


class InvalidStatusTransitionError(ValueError):
    """Raised when a document status transition is not allowed."""


class DocumentStatus(StrEnum):
    """Lifecycle status of a document in the processing pipeline."""

    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


_ALLOWED_TRANSITIONS: dict[DocumentStatus, set[DocumentStatus]] = {
    DocumentStatus.PENDING: {DocumentStatus.PROCESSING},
    DocumentStatus.PROCESSING: {
        DocumentStatus.COMPLETED,
        DocumentStatus.FAILED,
        DocumentStatus.PENDING,
    },
    DocumentStatus.COMPLETED: {DocumentStatus.PROCESSING},
    DocumentStatus.FAILED: {DocumentStatus.PROCESSING, DocumentStatus.PENDING},
}


def transition_status(current: DocumentStatus, target: DocumentStatus) -> DocumentStatus:
    """Validate and return the target status for a document transition.

    Args:
        current: Current document status.
        target: Desired next status.

    Returns:
        The target status if the transition is allowed.

    Raises:
        InvalidStatusTransitionError: If the transition is not permitted.
    """
    allowed = _ALLOWED_TRANSITIONS.get(current, set())
    if target not in allowed:
        msg = f"Cannot transition from {current!s} to {target!s}"
        raise InvalidStatusTransitionError(msg)
    return target
