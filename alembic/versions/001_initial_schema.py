"""Initial database schema."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create all application tables."""
    op.create_table(
        "documents",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("filename", sa.String(length=512), nullable=False),
        sa.Column("file_hash", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("page_count", sa.Integer(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('pending', 'processing', 'completed', 'failed')",
            name="documents_status_check",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("filename"),
    )
    op.create_index("ix_documents_filename", "documents", ["filename"], unique=True)
    op.create_index("ix_documents_file_hash", "documents", ["file_hash"], unique=False)

    op.create_table(
        "document_pages",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("document_id", sa.BigInteger(), nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=False),
        sa.Column("page_hash", sa.String(length=64), nullable=False),
        sa.Column("processed", sa.Boolean(), nullable=False),
        sa.Column("content_found", sa.Boolean(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.CheckConstraint("page_number > 0", name="document_pages_page_number_positive"),
        sa.ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("document_id", "page_number", name="document_pages_document_page_uq"),
    )
    op.create_index("document_pages_document_id_idx", "document_pages", ["document_id"], unique=False)

    op.create_table(
        "abbreviations",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("document_id", sa.BigInteger(), nullable=False),
        sa.Column("abbreviation", sa.String(length=512), nullable=False),
        sa.Column("expansion", sa.Text(), nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("document_id", "abbreviation", name="abbreviations_document_abbr_uq"),
    )
    op.create_index("abbreviations_document_id_idx", "abbreviations", ["document_id"], unique=False)

    op.create_table(
        "terms",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("document_id", sa.BigInteger(), nullable=False),
        sa.Column("term", sa.String(length=512), nullable=False),
        sa.Column("definition", sa.Text(), nullable=False),
        sa.Column("item_number", sa.String(length=64), nullable=True),
        sa.Column("page_number", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "document_id",
            "term",
            "item_number",
            name="terms_document_term_item_uq",
            postgresql_nulls_not_distinct=True,
        ),
    )
    op.create_index("terms_document_id_idx", "terms", ["document_id"], unique=False)


def downgrade() -> None:
    """Drop all application tables."""
    op.drop_index("terms_document_id_idx", table_name="terms")
    op.drop_table("terms")
    op.drop_index("abbreviations_document_id_idx", table_name="abbreviations")
    op.drop_table("abbreviations")
    op.drop_index("document_pages_document_id_idx", table_name="document_pages")
    op.drop_table("document_pages")
    op.drop_index("ix_documents_file_hash", table_name="documents")
    op.drop_index("ix_documents_filename", table_name="documents")
    op.drop_table("documents")
