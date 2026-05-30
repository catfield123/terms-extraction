"""Inference client protocol."""

from typing import Protocol

from doc_extractor.schemas.extraction import PageExtractionResult

__all__ = ["InferenceClient"]


class InferenceClient(Protocol):
    """Protocol for vision-language extraction backends."""

    async def extract_page(self, image_png: bytes) -> PageExtractionResult:
        """Extract terms and abbreviations from a single page image.

        Args:
            image_png: PNG-encoded page image bytes.

        Returns:
            Structured extraction result for the page.
        """
        ...
