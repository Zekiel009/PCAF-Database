# ESG Carbon Data Extraction Tool — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Streamlit web app that extracts Scope 1/2/3 emissions, carbon reduction, and intensity data from uploaded ESG PDFs and displays results in cards with source page images.

**Architecture:** Three independent modules — `llm_client.py` wraps DeepSeek API, `pdf_renderer.py` renders PDF pages as images, `engine.py` orchestrates extraction. `app.py` is the Streamlit UI consuming the engine.

**Tech Stack:** Python 3.10+, Streamlit, pdfplumber, PyMuPDF, OpenAI SDK (for DeepSeek API)

---

## File Structure

```
PCAF-Database/
├── app.py                      # Streamlit entry point (NEW)
├── extraction/
│   ├── __init__.py             # (NEW)
│   ├── engine.py               # Core extraction function (NEW)
│   └── llm_client.py           # DeepSeek API wrapper (NEW)
├── utils/
│   ├── __init__.py             # (NEW)
│   └── pdf_renderer.py         # PyMuPDF page-to-image rendering (NEW)
├── requirements.txt            # Dependencies (NEW)
├── .env                        # Already exists, UPDATE for new model
└── CLAUDE.md                   # Already exists
```

---

### Task 1: Create requirements.txt

**Files:**
- Create: `requirements.txt`

- [ ] **Step 1: Write requirements.txt**

```txt
streamlit>=1.28.0
pdfplumber>=0.10.0
PyMuPDF>=1.24.0
openai>=1.30.0
python-dotenv>=1.0.0
Pillow>=10.0.0
```

- [ ] **Step 2: Install dependencies**

Run: `pip install -r requirements.txt`
Expected: All packages install without error.

- [ ] **Step 3: Commit**

```bash
git add requirements.txt
git commit -m "chore: add project dependencies"
```

---

### Task 2: Create DeepSeek LLM client

**Files:**
- Create: `extraction/__init__.py`
- Create: `extraction/llm_client.py`

- [ ] **Step 1: Create package init**

```python
# extraction/__init__.py
```

- [ ] **Step 2: Write llm_client.py**

```python
# extraction/llm_client.py
import os
import json
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

_client = OpenAI(
    api_key=os.environ["DEEPSEEK_API_KEY"],
    base_url=os.environ["DEEPSEEK_BASE_URL"],
)

MODEL = os.environ.get("DEEPSEEK_MODEL", "deepseek-v4-flash")
TIMEOUT = 60


def _build_prompt(candidate_pages: list[tuple[int, str]]) -> str:
    """Build the extraction prompt from candidate page texts."""
    pages_text = "\n\n".join(
        f"--- 第 {p} 页 ---\n{t}" for p, t in candidate_pages
    )
    return f"""从以下ESG报告页面的文本中，提取碳排放相关数据。

字段说明：
- year: 报告年度（整数，如 2024）
- scope1: 范围一排放量（数值，单位统一转换为吨CO₂e，不要带逗号）
- scope2_market: 范围二排放量-市场基准（数值，单位统一转换为吨CO₂e）
- scope2_location: 范围二排放量-位置基准（数值，如无则为null）
- scope3: 范围三排放量（数值，如无则为null）
- carbon_reduction: 碳减排量或目标描述（文本，如"较上年减少5.2%"，如无则为null）
- intensity: 排放强度数值（如无则为null）
- intensity_unit: 排放强度单位（如无则为null）
- source_page: 数据来源页码（整数）

重要规则：
1. 原始数据单位可能是万吨/千克等，请统一转换为吨CO₂e
2. 如果有多个年度的数据，每年度作为一个独立对象返回
3. source_page 填写数据实际所在的PDF页码
4. 只提取报告中明确出现的数据，不要编造
5. 如果没有找到任何碳排放数据，返回空数组 []

以JSON数组格式返回，如：
[{{"year": 2024, "scope1": 27677000, "scope2_market": 204000, "scope2_location": null, "scope3": null, "carbon_reduction": null, "intensity": 946.8, "intensity_unit": "g CO₂/tonne-km", "source_page": 36}}]

PDF页面文本：
{pages_text}
"""


def extract_from_pages(candidate_pages: list[tuple[int, str]]) -> list[dict]:
    """Send candidate page texts to DeepSeek and parse structured result."""
    prompt = _build_prompt(candidate_pages)

    try:
        response = _client.chat.completions.create(
            model=MODEL,
            messages=[
                {
                    "role": "system",
                    "content": "你是一个ESG碳排放数据分析助手。你只返回JSON数组，不添加任何解释。",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.1,
            timeout=TIMEOUT,
        )
    except Exception as e:
        raise RuntimeError(f"DeepSeek API调用失败: {e}") from e

    content = response.choices[0].message.content.strip()

    # Strip markdown code fences if present
    if content.startswith("```"):
        content = content.split("\n", 1)[1]
        if content.endswith("```"):
            content = content[:-3]
        content = content.strip()

    try:
        data = json.loads(content)
    except json.JSONDecodeError:
        # Try to extract JSON array from mixed text
        import re
        match = re.search(r"\[.*\]", content, re.DOTALL)
        if match:
            data = json.loads(match.group(0))
        else:
            raise RuntimeError(f"无法解析LLM返回内容: {content[:200]}")

    if not isinstance(data, list):
        raise RuntimeError(f"LLM返回格式错误，应为数组: {content[:200]}")

    return data
```

- [ ] **Step 3: Verify the module imports cleanly**

Run: `python -c "from extraction.llm_client import extract_from_pages; print('OK')"`
Expected: `OK`

- [ ] **Step 4: Commit**

```bash
git add extraction/__init__.py extraction/llm_client.py
git commit -m "feat: add DeepSeek LLM client for carbon data extraction"
```

---

### Task 3: Create PDF page renderer

**Files:**
- Create: `utils/__init__.py`
- Create: `utils/pdf_renderer.py`

- [ ] **Step 1: Create package init**

```python
# utils/__init__.py
```

- [ ] **Step 2: Write pdf_renderer.py**

```python
# utils/pdf_renderer.py
import fitz  # PyMuPDF


def render_pages(pdf_bytes: bytes, page_numbers: list[int]) -> dict[int, bytes]:
    """Render specific PDF pages to PNG images at 200 DPI.

    Args:
        pdf_bytes: Raw PDF file content
        page_numbers: List of 1-indexed page numbers to render

    Returns:
        Dict mapping page_number -> PNG image bytes
    """
    result = {}
    # Track unique pages — if same page requested multiple times, render once
    unique_pages = set(page_numbers)

    doc = fitz.open(stream=pdf_bytes, filetype="pdf")

    zoom = 200 / 72  # 200 DPI

    for page_num in sorted(unique_pages):
        # fitz uses 0-indexed pages
        page_idx = page_num - 1
        if page_idx < 0 or page_idx >= len(doc):
            continue

        page = doc[page_idx]
        mat = fitz.Matrix(zoom, zoom)
        pix = page.get_pixmap(matrix=mat)

        result[page_num] = pix.tobytes("png")

    doc.close()
    return result
```

- [ ] **Step 3: Verify import**

Run: `python -c "from utils.pdf_renderer import render_pages; print('OK')"`
Expected: `OK`

- [ ] **Step 4: Commit**

```bash
git add utils/__init__.py utils/pdf_renderer.py
git commit -m "feat: add PDF page renderer with PyMuPDF"
```

---

### Task 4: Create extraction engine

**Files:**
- Create: `extraction/engine.py`

- [ ] **Step 1: Write engine.py**

```python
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
    text_lower = [(p, t.lower()) for p, t in page_texts]
    candidates = [
        (p, t) for (p, t), (_, tl) in zip(page_texts, text_lower)
        if any(kw in tl for kw in KEYWORDS)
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
    page_images = render_pages(pdf_bytes, source_pages)

    return {"data": data, "page_images": page_images, "error": None}
```

- [ ] **Step 2: Verify import**

Run: `python -c "from extraction.engine import extract_carbon_data; print('OK')"`
Expected: `OK`

- [ ] **Step 3: Commit**

```bash
git add extraction/engine.py
git commit -m "feat: add extraction engine with keyword filter + LLM pipeline"
```

---

### Task 5: Create Streamlit UI

**Files:**
- Create: `app.py`

- [ ] **Step 1: Write app.py**

```python
# app.py
import tempfile
import streamlit as st
from extraction.engine import extract_carbon_data

st.set_page_config(page_title="ESG 碳排放数据提取", layout="wide")
st.title("ESG 碳排放数据提取")
st.caption("上传ESG报告PDF，自动提取Scope 1/2/3排放数据、碳减排及强度指标")

uploaded_file = st.file_uploader("选择PDF文件", type=["pdf"])

if uploaded_file is None:
    st.info("请上传一个ESG报告PDF文件")
    st.stop()

if uploaded_file.type != "application/pdf":
    st.warning("请上传PDF格式的文件")
    st.stop()

# --- Extraction ---
with st.spinner("正在分析PDF..."):
    pdf_bytes = uploaded_file.read()
    result = extract_carbon_data(pdf_bytes)

if result["error"]:
    st.error(result["error"])
    if "API" in result["error"]:
        st.button("重试", on_click=st.rerun)
    st.stop()

if not result["data"]:
    st.info("未能从该PDF中提取到碳排放数据")
    st.stop()

# --- Display results ---
st.success(f"提取完成，共找到 {len(result['data'])} 条数据")

# Sort by year (newest first), then by company/scope
sorted_data = sorted(
    result["data"],
    key=lambda d: (d.get("year", 0) or 0),
    reverse=True,
)

FIELD_LABELS = [
    ("scope1", "Scope 1 排放"),
    ("scope2_market", "Scope 2 排放 (Market-based)"),
    ("scope2_location", "Scope 2 排放 (Location-based)"),
    ("scope3", "Scope 3 排放"),
    ("carbon_reduction", "碳减排"),
    ("intensity", "排放强度"),
]

def format_value(value, unit=None):
    """Format numeric values with thousands separator, return str or '—'."""
    if value is None:
        return "—"
    if isinstance(value, (int, float)):
        s = f"{value:,.0f}"
    else:
        s = str(value)
    if unit:
        s += f" {unit}"
    return s

for item in sorted_data:
    year = item.get("year", "未知")
    with st.container(border=True):
        st.subheader(f"{year} 年度" if year != "未知" else "数据")

        # Data table
        rows = []
        for key, label in FIELD_LABELS:
            val = item.get(key)
            if key in ("scope1", "scope2_market", "scope2_location", "scope3"):
                rows.append((label, format_value(val, "t CO₂e")))
            elif key == "intensity":
                unit = item.get("intensity_unit")
                rows.append((label, format_value(val, unit)))
            else:
                rows.append((label, format_value(val)))

        col1, col2 = st.columns([1, 2])
        with col1:
            for label, val in rows:
                st.metric(label=label, value=val)

        # Source page image
        source_page = item.get("source_page")
        if source_page and source_page in result["page_images"]:
            with col2:
                st.image(
                    result["page_images"][source_page],
                    caption=f"来源: 第 {source_page} 页",
                    use_container_width=True,
                )

        st.divider()
```

- [ ] **Step 2: Start app and verify it launches**

Run: `streamlit run app.py --server.port=8000`
Expected: App starts, opening browser shows the upload page.

- [ ] **Step 3: Commit**

```bash
git add app.py
git commit -m "feat: add Streamlit UI for ESG carbon data extraction"
```

---

### Task 6: Smoke test with existing ESG PDF

**Files:**
- None (test only)

- [ ] **Step 1: Run extraction on an existing PDF**

Run: `python -c "
from extraction.engine import extract_carbon_data
with open('Raw Files/国航esg.pdf', 'rb') as f:
    result = extract_carbon_data(f.read())
print('Data:', len(result['data']))
print('Images:', len(result['page_images']))
print('Error:', result['error'])
for d in result['data']:
    print(d)
"`

Expected: At least 1 data item extracted, with page images rendered. Error should be None.

- [ ] **Step 2: Verify UI with the same file**

Open `http://localhost:8000`, upload `Raw Files/国航esg.pdf`, verify result cards display with page images.

- [ ] **Step 3: Commit (if any fixes needed)**

Only commit if the smoke test revealed issues that needed fixes.

---

## Self-Review Summary

- **Spec coverage**: All spec requirements covered — text extraction, keyword filter, LLM parsing, page rendering, Streamlit UI, error states, all edge cases.
- **No placeholders**: Every step has complete code, no TODOs or references to undefined types.
- **Type consistency**: `extract_carbon_data` returns `dict` with `data`, `page_images`, `error` keys consistently across engine and UI. `render_pages` signature matches its call site.
