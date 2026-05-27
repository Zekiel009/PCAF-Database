# ESG PDF Carbon Data Extraction Tool — Design Spec

## Overview

A web tool that lets users upload any ESG report (PDF), automatically extracts carbon emission data (Scope 1/2/3, carbon reduction, intensity metrics), and displays results in cards with source page images from the PDF.

## Architecture

```
PDF Upload → pdfplumber (text extraction) → Keyword filter (candidate pages)
  → DeepSeek API (structured extraction) → JSON result + page mapping
  → PyMuPDF (page rendering) → Streamlit UI (cards + images)
```

Two independent modules with no shared state:

- **Extraction Engine**: A function `extract_carbon_data(pdf_path) -> list[dict]`. Input is a file path, output is structured data with source page numbers.
- **Streamlit UI**: Handles file upload, calls the engine, renders results.

## Extraction Engine

### Step 1: Text extraction
- Use `pdfplumber` to open PDF and iterate all pages
- Extract text from each page: `page.extract_text()`

### Step 2: Keyword-based candidate filter
Scan each page's text for any of these keywords (case-insensitive):
- 范围一/二/三, 范畴一/二/三, Scope 1/2/3
- 碳排放, 减排, carbon reduction, emission
- 温室气体, GHG, CO2, CO₂
- 强度, intensity

Pages with at least one match become candidate pages. Only these are sent to the LLM.

### Step 3: LLM structured extraction
- Join candidate page texts into a single prompt with page number markers
- Send to DeepSeek API (`deepseek-v4-flash`) with system prompt instructing it to extract:
  - `year`: reporting year (int)
  - `scope1`: Scope 1 emissions (numeric, tonnes CO₂e)
  - `scope2_market`: Scope 2 market-based (numeric, tonnes CO₂e)
  - `scope2_location`: Scope 2 location-based (numeric, tonnes CO₂e, nullable)
  - `scope3`: Scope 3 emissions (numeric, tonnes CO₂e, nullable)
  - `carbon_reduction`: emission reduction amount or target (string, nullable)
  - `reduction_pct`: reduction percentage target (string, nullable)
  - `intensity`: emission intensity value (numeric, nullable)
  - `intensity_unit`: intensity unit string (nullable)
  - `source_page`: page number where this data was found (int)
- Response format: JSON array of objects
- Handle cases where only single-year or multi-year data exists

### Step 4: Page rendering
- Use `fitz` (PyMuPDF) to render each source_page to a PNG image
- Resolution: 200 DPI
- Cache rendered images to avoid re-rendering same pages
- Multiple data points on the same page share one rendered image

## Streamlit UI

### Layout (top to bottom)
1. **Title bar**: "ESG 碳排放数据提取" 
2. **Upload zone**: `st.file_uploader` accepting PDF only, with drag-and-drop
3. **Progress indicator**: status text + spinner during extraction
4. **Results section**: one card per year of data

### Result card structure
Each card (`st.container`):
- **Header**: "2024 年度" (year badge)
- **Data table** (2 columns × N rows):

| 字段 | 数值 |
|------|------|
| Scope 1 排放 | 27,677,000 t CO₂e |
| Scope 2 排放 (Market) | 204,000 t CO₂e |
| Scope 2 排放 (Location) | — |
| Scope 3 排放 | — |
| 碳减排 | 较上年减少 5.2% |
| 排放强度 | 946.8 g CO₂/tonne-km |

- **Source page image**: `st.image(page_image, caption="来源: 第 X 页")` below the table
- Cards stacked vertically, newest year first

### Error states
- Not a PDF → warning message
- PDF with no carbon data found → "未检测到碳排放数据"
- API error → error message with retry button
- Empty extraction result → "未能从该 PDF 中提取到碳排放数据，请手动检查"

## File Structure

```
PCAF-Database/
├── app.py                    # Streamlit entry point
├── extraction/
│   ├── engine.py             # Core extraction function
│   └── llm_client.py         # DeepSeek API wrapper
├── utils/
│   └── pdf_renderer.py       # PyMuPDF page-to-image rendering
├── .env                      # API key and config
└── requirements.txt          # Dependencies
```

## Dependencies

```
streamlit
pdfplumber
PyMuPDF
openai                           # Using OpenAI-compatible SDK for DeepSeek
python-dotenv
Pillow
```

## Edge Cases

- **Scanned PDFs**: pdfplumber may extract empty text. Gracefully fail with a message suggesting OCR.
- **Large PDFs (>200 pages)**: Keyword filter ensures we only process candidate pages.
- **Multi-language**: ESG reports may be in Chinese, English, or bilingual. DeepSeek handles both.
- **Duplicate pages**: Same source_page for multiple data items — render once, reuse.
- **Missing fields**: Display "—" for nil values in the UI.
- **API timeout**: Set 60s timeout, show retry option on failure.
