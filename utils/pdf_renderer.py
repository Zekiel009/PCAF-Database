# utils/pdf_renderer.py
import fitz  # PyMuPDF


def render_pages(pdf_bytes: bytes, page_numbers: list[int]) -> dict[int, bytes]:
    """Render specific PDF pages to PNG images at 200 DPI.

    Args:
        pdf_bytes: Raw PDF file content
        page_numbers: List of 1-indexed page numbers to render.

    Returns:
        Dict mapping page_number -> PNG image bytes.
        Out-of-range page numbers are silently skipped.
    """
    result = {}
    unique_pages = set(page_numbers)

    zoom = 200 / 72  # 200 DPI

    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        for page_num in sorted(unique_pages):
            page_idx = page_num - 1
            if page_idx < 0 or page_idx >= len(doc):
                continue

            page = doc[page_idx]
            mat = fitz.Matrix(zoom, zoom)
            pix = page.get_pixmap(matrix=mat)

            result[page_num] = pix.tobytes("png")

    return result
