"""
ESG Report Downloader — HK Utilities Industry
Downloads ESG/sustainability reports for 10 HK-listed utility companies.
Dependencies: requests (third-party) + stdlib only.
"""

import time
import re
from pathlib import Path
from urllib.parse import urljoin, urlparse
from html.parser import HTMLParser

import requests


# ---------------------------------------------------------------------------
# Report definitions
# ---------------------------------------------------------------------------

REPORTS = [
    {
        "company": "CLP Holdings",
        "ticker": "0002.HK",
        "filename": "CLP_Holdings_2024_ESG.pdf",
        "strategy": "direct",
        "url": "https://www1.hkexnews.hk/listedco/listconews/sehk/2025/0307/2025030700409.pdf",
    },
    {
        "company": "HK Electric Investments",
        "ticker": "2638.HK",
        "filename": "HK_Electric_2024_ESG.pdf",
        "strategy": "direct",
        "url": "https://www.hkelectric.com/documents/en/InvestorRelations/InvestorRelations_GLNCS/Documents/2025/ESR2024%20full%20version.pdf",
    },
    {
        "company": "Towngas / HK & China Gas",
        "ticker": "0003.HK",
        "filename": "Towngas_2024_ESG.pdf",
        "strategy": "direct",
        "url": "https://storage.towngas.com/static-site/ESG/ESG-Report-2024/towngas-esgr2024-full-en.pdf",
    },
    {
        "company": "China Resources Gas",
        "ticker": "1193.HK",
        "filename": "China_Resources_Gas_2024_ESG.pdf",
        "strategy": "direct",
        "url": "https://en.crc.com.hk/csrreports/2025-03-31/29b1bd77-284c-4fd3-b62d-200211f23899.pdf",
    },
    {
        "company": "ENN Energy",
        "ticker": "2688.HK",
        "filename": "ENN_Energy_2024_ESG.pdf",
        "strategy": "direct",
        "url": "https://www.ennenergy.com/media/ylzhvkf1/esr313241-e_2024esgreport.pdf",
    },
    {
        "company": "China Gas Holdings",
        "ticker": "0384.HK",
        "filename": "China_Gas_Holdings_2023_ESG.pdf",
        "strategy": "scrape",
        "url": "https://www.chinagasholdings.com.hk/",
        "fallback_url": "https://www1.hkexnews.hk/listedco/listconews/sehk/2024/0325/2024032501707.pdf",
    },
    {
        "company": "Beijing Enterprises Holdings",
        "ticker": "0392.HK",
        "filename": "Beijing_Enterprises_2022_ESG.pdf",
        "strategy": "direct",
        "url": "https://doc.irasia.com/listco/hk/behl/annual/2022/esr.pdf",
    },
    {
        "company": "Kunlun Energy",
        "ticker": "0135.HK",
        "filename": "Kunlun_Energy_2024_Annual.pdf",
        "strategy": "direct",
        "url": "https://www.kunlun.com.hk/r/s2/pdf/2024%E5%B9%B4%E5%BA%A6%E6%8A%A5%E5%91%8A-%E8%8B%B1.pdf",
    },
    {
        "company": "China Resources Power",
        "ticker": "0836.HK",
        "filename": "China_Resources_Power_2024_ESG.pdf",
        "strategy": "direct",
        "url": "https://doc.irasia.com/listco/hk/chinapower/annual/2024/esr.pdf",
    },
    {
        "company": "Huaneng Power International",
        "ticker": "0902.HK",
        "filename": "Huaneng_Power_2024_ESG.pdf",
        "strategy": "direct",
        "url": "https://www.chng.com.cn/en/documents/816545/837789/19099cdc-07b5-41e9-a6dc-b68697165ffd.pdf",
    },
]

OUTPUT_DIR = Path("Utilities")
MIN_PDF_SIZE = 10_000  # 10 KB


# ---------------------------------------------------------------------------
# Session
# ---------------------------------------------------------------------------

def build_session() -> requests.Session:
    """Creates a requests.Session with realistic Chrome browser headers."""
    session = requests.Session()
    session.headers.update({
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/122.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate, br",
        "Connection": "keep-alive",
    })
    return session


# ---------------------------------------------------------------------------
# HTML parsing
# ---------------------------------------------------------------------------

class PDFLinkExtractor(HTMLParser):
    """Collects all <a href="*.pdf"> links from HTML, resolving relative URLs."""

    def __init__(self, base_url: str):
        super().__init__()
        self.base_url = base_url
        self.pdf_links: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "a":
            return
        attr_dict = dict(attrs)
        href = attr_dict.get("href") or ""
        if href.lower().endswith(".pdf"):
            absolute = urljoin(self.base_url, href)
            self.pdf_links.append(absolute)


def score_pdf_links(links: list[str]) -> str | None:
    """
    Scores scraped PDF links by keyword match and returns the best one.
    Scoring: +3 'esg', +2 'sustainability', +2 '2024', +1 'annual', +1 'en'.
    """
    if not links:
        return None

    def score(url: str) -> int:
        low = url.lower()
        s = 0
        if "esg" in low:
            s += 3
        if "sustainability" in low:
            s += 2
        if "2024" in low:
            s += 2
        if "annual" in low:
            s += 1
        if re.search(r'[/_\-]en[/_\-.]', low):
            s += 1
        return s

    return max(links, key=score)


# ---------------------------------------------------------------------------
# URL resolution
# ---------------------------------------------------------------------------

def resolve_url(session: requests.Session, entry: dict) -> str:
    """
    Returns the URL to download.
    - 'direct': return entry['url'] as-is.
    - 'scrape': GET the page, extract + score PDF links; fall back to fallback_url.
    """
    if entry["strategy"] == "direct":
        return entry["url"]

    # scrape strategy
    page_url = entry["url"]
    fallback = entry.get("fallback_url", "")
    print(f"  Scraping {page_url} ...")
    try:
        resp = session.get(page_url, timeout=20)
        resp.raise_for_status()
        parser = PDFLinkExtractor(base_url=page_url)
        parser.feed(resp.text)
        best = score_pdf_links(parser.pdf_links)
        if best:
            print(f"  Found PDF link: {best}")
            return best
    except Exception as exc:
        print(f"  Scrape failed ({exc}); using fallback URL")

    if not fallback:
        raise RuntimeError(f"No fallback URL for {entry['company']}")
    print(f"  Using fallback: {fallback}")
    return fallback


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

def is_valid_pdf(data: bytes) -> bool:
    """Returns True if data looks like a real PDF (magic bytes + minimum size)."""
    return len(data) >= MIN_PDF_SIZE and data[:4] == b"%PDF"


# ---------------------------------------------------------------------------
# Download
# ---------------------------------------------------------------------------

def download_pdf(session: requests.Session, url: str, filepath: Path) -> bool:
    """
    Streams the download, buffers in memory, validates, then writes to disk.
    Retries up to 3 times with exponential backoff (2s, 4s).
    Returns True on success.
    """
    max_attempts = 3
    for attempt in range(1, max_attempts + 1):
        try:
            resp = session.get(url, stream=True, timeout=60)

            # Permanent errors — don't retry
            if resp.status_code in (403, 404):
                print(f"  HTTP {resp.status_code} — skipping (permanent error)")
                return False

            resp.raise_for_status()

            # Check Content-Type for early HTML detection
            content_type = resp.headers.get("Content-Type", "")
            if "text/html" in content_type:
                print(f"  Server returned HTML instead of PDF (Content-Type: {content_type})")
                return False

            # Buffer entire response in memory before writing
            chunks = []
            for chunk in resp.iter_content(chunk_size=65536):
                if chunk:
                    chunks.append(chunk)
            data = b"".join(chunks)

            if not is_valid_pdf(data):
                first_bytes = data[:8]
                print(f"  Invalid PDF (first 8 bytes: {first_bytes!r}, size: {len(data)} bytes)")
                # HTML error pages served as 200 OK — no point retrying
                if data[:1] in (b"<", b"{"):
                    return False
                if attempt < max_attempts:
                    wait = 2 ** attempt
                    print(f"  Retrying in {wait}s (attempt {attempt}/{max_attempts}) ...")
                    time.sleep(wait)
                    continue
                return False

            filepath.write_bytes(data)
            size_kb = len(data) // 1024
            print(f"  [OK] Saved {filepath.name} ({size_kb} KB)")
            return True

        except requests.exceptions.Timeout:
            if attempt < max_attempts:
                wait = 2 ** attempt
                print(f"  Timeout — retrying in {wait}s (attempt {attempt}/{max_attempts}) ...")
                time.sleep(wait)
            else:
                print(f"  Timeout after {max_attempts} attempts — giving up")
                return False

        except requests.exceptions.RequestException as exc:
            if attempt < max_attempts:
                wait = 2 ** attempt
                print(f"  Error ({exc}) — retrying in {wait}s (attempt {attempt}/{max_attempts}) ...")
                time.sleep(wait)
            else:
                print(f"  Error after {max_attempts} attempts: {exc}")
                return False

    return False


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------

def download_all(reports: list[dict]) -> dict:
    """
    Downloads all reports into OUTPUT_DIR.
    Skips files that already exist and are > MIN_PDF_SIZE bytes.
    Returns a summary dict with 'success', 'skipped', 'failed' counts.
    """
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    session = build_session()
    summary = {"success": 0, "skipped": 0, "failed": 0}

    for entry in reports:
        company = entry["company"]
        filename = entry["filename"]
        filepath = OUTPUT_DIR / filename

        print(f"\n[{entry['ticker']}] {company}")

        # Skip-if-exists check
        if filepath.exists() and filepath.stat().st_size > MIN_PDF_SIZE:
            size_kb = filepath.stat().st_size // 1024
            print(f"  [SKIP] Already exists ({size_kb} KB)")
            summary["skipped"] += 1
            continue

        try:
            url = resolve_url(session, entry)
        except Exception as exc:
            print(f"  [FAIL] Could not resolve URL: {exc}")
            summary["failed"] += 1
            continue

        success = download_pdf(session, url, filepath)
        if success:
            summary["success"] += 1
        else:
            summary["failed"] += 1

    return summary


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    print("=" * 60)
    print("ESG Report Downloader — HK Utilities Industry")
    print(f"Output directory: {OUTPUT_DIR.resolve()}")
    print("=" * 60)

    result = download_all(REPORTS)

    print("\n" + "=" * 60)
    print("Summary")
    print("=" * 60)
    print(f"  Success : {result['success']}")
    print(f"  Skipped : {result['skipped']}")
    print(f"  Failed  : {result['failed']}")
    total = result["success"] + result["skipped"] + result["failed"]
    print(f"  Total   : {total} / {len(REPORTS)}")
    print("=" * 60)


if __name__ == "__main__":
    main()
