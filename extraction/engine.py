# extraction/engine.py
import io
import pdfplumber
from extraction.llm_client import extract_from_pages
from utils.pdf_renderer import render_pages

KEYWORDS = [
    "范围一", "范围二", "范围三",
    "范畴一", "范畴二", "范畴三",
    "scope 1", "scope 2", "scope 3",
    "碳排放", "减排", "carbon reduction", "emission",
    "温室气体", "ghg", "co2", "co₂",
    "强度", "intensity",
]


def extract_carbon_data(pdf_bytes: bytes) -> dict:
    """Main extraction function.

    Args:
        pdf_bytes: Raw PDF file content

    Returns:
        {
            "data": [list of extraction result dicts],
            "page_images": {page_num: PNG bytes},
            "error": None or error message string
        }
    """
    # Step 1: Extract text from all pages
    page_texts = []
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        for i, page in enumerate(pdf.pages):
            text = page.extract_text() or ""
            page_texts.append((i + 1, text))  # 1-indexed

    # Step 2: Filter candidate pages by keywords
    candidates = [
        (p, t) for p, t in page_texts
        if any(kw in t.lower() for kw in KEYWORDS)
    ]

    if not candidates:
        return {"data": [], "page_images": {}, "error": "未检测到碳排放数据"}

    # Step 3: LLM extraction
    try:
        data = extract_from_pages(candidates)
    except Exception as e:
        return {"data": [], "page_images": {}, "error": str(e)}

    if not data:
        return {"data": [], "page_images": {}, "error": "未能从该PDF中提取到碳排放数据，请手动检查"}

    # Step 4: Render source pages
    source_pages = list({d.get("source_page") for d in data if d.get("source_page")})
    try:
        page_images = render_pages(pdf_bytes, source_pages)
    except Exception:
        page_images = {}

    error_msg = None if page_images else "页面渲染失败，数据提取结果正常"
    return {"data": data, "page_images": page_images, "error": error_msg}
