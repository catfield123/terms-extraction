"""Pydantic models for pipeline processing."""

from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

__all__ = ["PageContext", "ProcessingStats"]


class PageContext(BaseModel):
    """Context for processing a single PDF page."""

    model_config = ConfigDict(frozen=True)

    document_id: int
    filename: str
    page_number: int
    page_count: int
    page_hash: str
    image_png: bytes


class ProcessingStats(BaseModel):
    """Aggregated counters for a worker run."""

    documents_total: int = 0
    documents_skipped: int = 0
    documents_processed: int = 0
    documents_failed: int = 0
    pages_processed: int = 0
    pages_skipped: int = 0
    pages_failed: int = 0
    abbreviations_saved: int = 0
    terms_saved: int = 0
    pdf_paths: list[Path] = Field(default_factory=list)
