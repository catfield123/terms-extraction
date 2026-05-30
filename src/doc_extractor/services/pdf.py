"""PDF rendering utilities."""

from io import BytesIO

from pdf2image import convert_from_path

from doc_extractor.services.hashing import hash_bytes

__all__ = ["render_pdf_pages", "page_png_hash"]


def render_pdf_pages(pdf_path: str, dpi: int) -> list[bytes]:
    """Render all pages of a PDF to PNG byte strings.

    Args:
        pdf_path: Path to the PDF file.
        dpi: Resolution for rendering.

    Returns:
        List of PNG-encoded page images in order.
    """
    images = convert_from_path(pdf_path, dpi=dpi, fmt="png")
    result: list[bytes] = []
    for image in images:
        buffer = BytesIO()
        image.save(buffer, format="PNG")
        result.append(buffer.getvalue())
    return result


def page_png_hash(png_bytes: bytes) -> str:
    """Compute hash of a rendered page PNG.

    Args:
        png_bytes: PNG image bytes.

    Returns:
        SHA-256 hex digest of the PNG bytes.
    """
    return hash_bytes(png_bytes)
