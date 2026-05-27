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

_NUMERIC_FIELDS = ("scope1", "scope2_market", "scope2_location", "scope3", "intensity")


def _validate_data(data: list[dict], total_pages: int) -> list[dict]:
    """Filter and clean LLM-extracted data. Drops invalid records."""
    valid = []
    for d in data:
        # Validate numeric fields are non-negative numbers or None
        ok = True
        for field in _NUMERIC_FIELDS:
            val = d.get(field)
            if val is not None:
                if not isinstance(val, (int, float)) or val < 0:
                    ok = False
                    break
        if not ok:
            continue

        # Validate year is plausible
        year = d.get("year")
        if year is not None and isinstance(year, (int, float)):
            if year < 2000 or year > 2100:
                continue

        # Validate source_page is within range
        sp = d.get("source_page")
        if sp is not None:
            if not isinstance(sp, int) or sp < 1 or sp > total_pages:
                d["source_page"] = None  # Clear invalid page refs

        valid.append(d)
    return valid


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
        total_pages = len(pdf.pages)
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
        raw_data = extract_from_pages(candidates)
    except Exception as e:
        return {"data": [], "page_images": {}, "error": str(e)}

    if not raw_data:
        return {"data": [], "page_images": {}, "error": "未能从该PDF中提取到碳排放数据，请手动检查"}

    # Step 4: Validate extracted data
    data = _validate_data(raw_data, total_pages)
    if not data:
        return {"data": [], "page_images": {}, "error": "提取数据校验失败，请手动检查"}

    # Step 5: Render source pages
    source_pages = list({d.get("source_page") for d in data if d.get("source_page")})
    rendering_failed = False
    try:
        page_images = render_pages(pdf_bytes, source_pages)
    except Exception:
        page_images = {}
        rendering_failed = True

    error_msg = None
    if rendering_failed:
        error_msg = "页面渲染异常，数据提取结果正常"
    elif not page_images and source_pages:
        error_msg = "来源页码定位失败，数据提取结果正常"

    return {"data": data, "page_images": page_images, "error": error_msg}
