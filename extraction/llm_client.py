# extraction/llm_client.py
import os
import json
import re
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

_client = None


def _get_client():
    global _client
    if _client is None:
        _client = OpenAI(
            api_key=os.environ["DEEPSEEK_API_KEY"],
            base_url=os.environ["DEEPSEEK_BASE_URL"],
        )
    return _client

MODEL = os.environ.get("DEEPSEEK_MODEL", "deepseek-v4-flash")
TIMEOUT = 60
MAX_PROMPT_CHARS = 90000


def _build_prompt(candidate_pages: list[tuple[int, str]], max_chars: int = MAX_PROMPT_CHARS) -> str:
    """Build the extraction prompt from candidate page texts.

    Truncates pages if the prompt would exceed max_chars, keeping the
    most keyword-dense pages first.
    """
    template = """Extract carbon emission data from the following ESG report pages.

Fields:
- year: reporting year (integer, e.g. 2024)
- scope1: Scope 1 emissions (number, convert to tonnes CO2e, no commas)
- scope2_market: Scope 2 emissions market-based (number, convert to tonnes CO2e)
- scope2_location: Scope 2 emissions location-based (number, null if not found)
- scope3: Scope 3 emissions (number, null if not found)
- carbon_reduction: emission reduction amount or target description (text, e.g. "decreased 5.2% year-on-year", null if not found)
- intensity: emission intensity value (number, null if not found)
- intensity_unit: emission intensity unit (text, null if not found)
- source_page: page number where data was found (integer)

Rules:
1. Convert all units to tonnes CO2e (e.g. 10000 tonnes = 10000, 1 million tonnes = 1000000, 2767.7 万吨 = 27677000)
2. If multiple years of data exist, return one object per year
3. source_page must be the actual PDF page number where data appears
4. Only extract data explicitly present in the report, never fabricate
5. If no carbon data is found, return empty array []

Return as JSON array, example:
[{{"year": 2024, "scope1": 27677000, "scope2_market": 204000, "scope2_location": null, "scope3": null, "carbon_reduction": null, "intensity": 946.8, "intensity_unit": "g CO2/tonne-km", "source_page": 36}}]

PDF page texts:
{pages}
"""

    # Build pages text, truncating if needed
    pages_text = "\n\n".join(
        f"--- Page {p} ---\n{t}" for p, t in candidate_pages
    )

    prompt = template.format(pages=pages_text)

    # If prompt exceeds limit, trim lowest-text-density pages
    if len(prompt) > max_chars:
        # Keep pages with most text first (density heuristic)
        sorted_pages = sorted(candidate_pages, key=lambda pt: len(pt[1]), reverse=True)
        while len(prompt) > max_chars and len(sorted_pages) > 1:
            sorted_pages.pop()
            pages_text = "\n\n".join(
                f"--- Page {p} ---\n{t}" for p, t in sorted(
                    sorted_pages, key=lambda pt: pt[0]
                )
            )
            prompt = template.format(pages=pages_text)

    return prompt


def extract_from_pages(candidate_pages: list[tuple[int, str]], client=None) -> list[dict]:
    """Send candidate page texts to DeepSeek and parse structured result.

    Args:
        candidate_pages: List of (page_number, text) tuples
        client: Optional OpenAI client for testing. Uses default DeepSeek client if None.
    """
    if client is None:
        client = _get_client()

    prompt = _build_prompt(candidate_pages)

    try:
        response = client.chat.completions.create(
            model=MODEL,
            messages=[
                {
                    "role": "system",
                    "content": "You are an ESG carbon emission data analysis assistant. Return ONLY a JSON array, no explanations.",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.1,
            timeout=TIMEOUT,
        )
    except Exception as e:
        raise RuntimeError(f"DeepSeek API call failed: {e}") from e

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
        match = re.search(r"\[.*\]", content, re.DOTALL)
        if match:
            data = json.loads(match.group(0))
        else:
            raise RuntimeError(f"Failed to parse LLM response: {content[:200]}")

    if not isinstance(data, list):
        raise RuntimeError(f"LLM returned wrong format, expected array: {content[:200]}")

    return data
