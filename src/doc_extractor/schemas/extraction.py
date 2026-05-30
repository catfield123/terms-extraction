"""Pydantic schemas for structured model extraction output."""

from pydantic import BaseModel, Field, model_validator

__all__ = [
    "AbbreviationItem",
    "PageExtractionResult",
    "TermItem",
]


class AbbreviationItem(BaseModel):
    """A single abbreviation entry extracted from a document page."""

    abbreviation: str = Field(min_length=1, description="Сокращение как на странице.")
    expansion: str = Field(min_length=1, description="Расшифровка сокращения.")


class TermItem(BaseModel):
    """A single term and definition extracted from a document page."""

    term: str = Field(min_length=1, description="Термин как на странице.")
    definition: str = Field(min_length=1, description="Определение термина.")
    item_number: str | None = Field(
        default=None,
        description='Номер пункта (например "3.1"), если указан на странице.',
    )


class PageExtractionResult(BaseModel):
    """Structured extraction result for one page."""

    content_found: bool = Field(
        description="True if the page contains abbreviations or terms sections."
    )
    abbreviations: list[AbbreviationItem] = Field(
        default_factory=list,
        description="Abbreviation entries found on the page.",
    )
    terms: list[TermItem] = Field(
        default_factory=list,
        description="Term and definition entries found on the page.",
    )

    @model_validator(mode="after")
    def validate_no_content(self) -> "PageExtractionResult":
        """Ensure empty lists when no relevant content was found.

        Returns:
            Validated extraction result.

        Raises:
            ValueError: If content_found is false but lists are non-empty.
        """
        if not self.content_found and (self.abbreviations or self.terms):
            msg = "When content_found is false, abbreviations and terms must be empty."
            raise ValueError(msg)
        return self
