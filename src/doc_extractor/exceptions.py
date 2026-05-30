"""Domain-specific exceptions for the extraction pipeline."""

__all__ = [
    "DocExtractorError",
    "ExtractionParseError",
    "InferenceTimeoutError",
]


class DocExtractorError(Exception):
    """Base exception for document extractor errors."""


class ExtractionParseError(DocExtractorError):
    """Raised when model output cannot be parsed into the expected schema."""


class InferenceTimeoutError(DocExtractorError):
    """Raised when an inference request exceeds the configured timeout."""
