"""SQLAlchemy ORM models."""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

__all__ = [
    "Abbreviation",
    "Base",
    "Document",
    "DocumentPage",
    "Term",
]


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""


class Document(Base):
    """A PDF document registered for processing."""

    __tablename__ = "documents"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'processing', 'completed', 'failed')",
            name="documents_status_check",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    filename: Mapped[str] = mapped_column(String(512), unique=True, nullable=False, index=True)
    file_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    page_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    pages: Mapped[list["DocumentPage"]] = relationship(back_populates="document", cascade="all, delete-orphan")
    abbreviations: Mapped[list["Abbreviation"]] = relationship(back_populates="document", cascade="all, delete-orphan")
    terms: Mapped[list["Term"]] = relationship(back_populates="document", cascade="all, delete-orphan")


class DocumentPage(Base):
    """Processing state for a single page of a document."""

    __tablename__ = "document_pages"
    __table_args__ = (
        UniqueConstraint("document_id", "page_number", name="document_pages_document_page_uq"),
        CheckConstraint("page_number > 0", name="document_pages_page_number_positive"),
        Index("document_pages_document_id_idx", "document_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    document_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
    page_number: Mapped[int] = mapped_column(Integer, nullable=False)
    page_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    processed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    content_found: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    document: Mapped["Document"] = relationship(back_populates="pages")


class Abbreviation(Base):
    """An abbreviation extracted from a document."""

    __tablename__ = "abbreviations"
    __table_args__ = (
        UniqueConstraint("document_id", "abbreviation", name="abbreviations_document_abbr_uq"),
        Index("abbreviations_document_id_idx", "document_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    document_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
    abbreviation: Mapped[str] = mapped_column(String(512), nullable=False)
    expansion: Mapped[str] = mapped_column(Text, nullable=False)
    page_number: Mapped[int] = mapped_column(Integer, nullable=False)

    document: Mapped["Document"] = relationship(back_populates="abbreviations")


class Term(Base):
    """A term and definition extracted from a document."""

    __tablename__ = "terms"
    __table_args__ = (
        UniqueConstraint(
            "document_id",
            "term",
            "item_number",
            name="terms_document_term_item_uq",
            postgresql_nulls_not_distinct=True,
        ),
        Index("terms_document_id_idx", "document_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    document_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
    term: Mapped[str] = mapped_column(String(512), nullable=False)
    definition: Mapped[str] = mapped_column(Text, nullable=False)
    item_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    page_number: Mapped[int] = mapped_column(Integer, nullable=False)

    document: Mapped["Document"] = relationship(back_populates="terms")
