"""
Local PDF Financial Statement Extractor
========================================
Uses pdfplumber word-position-based extraction — NO API KEY REQUIRED.

Strategy:
  1. Scan every page for financial statement headers (keyword match)
  2. Detect year-column x-boundaries from the "March 31, XXXX" header words
  3. Reconstruct each row: label (left zone) + FY1 value + FY2 value
  4. Map row labels -> financial model fields via regex patterns
  5. Convert units (Millions / Crores / Billions / Thousands)

Handles:
  - Multi-page statements (BS assets + liabilities on separate pages)
  - Bracket negatives:  (10,229.1) -> -10229.1
  - Split-word artefacts: "C ost" -> "Cost"
  - Section headers with no values
  - Notes column (ignored)
  - Both Standalone and Consolidated (prefer Consolidated)
  - International report formats (US, European, Indian)
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

import pdfplumber

from models.company_data import ExtractionMetadata, FinancialData
from models.financial_statements import BalanceSheet, CashFlowStatement, IncomeStatement
from utils.logger import get_logger

log = get_logger()

# ---- Types -------------------------------------------------------------------
Row = Dict[str, Optional[float]]
RawTable = List[Dict]


# ---- Number helpers ----------------------------------------------------------

def _parse_number(text: str) -> Optional[float]:
    """
    Parse numbers from PDF text. Handles:
      Indian format: '4,84,968.5' -> 484968.5
      US format: '484,968.5' -> 484968.5
      Bracket negatives: '(10,229.1)' -> -10229.1
      Trailing negatives: '10,229-' -> -10229   [Layer 5]
      Non-breaking spaces / thin spaces           [Layer 5]
      Trailing percent sign: '15%' -> 15          [Layer 5]
      Dashes / Nil -> None
    """
    if not text:
        return None
    # Layer 5: normalise non-breaking and thin spaces before stripping
    text = text.replace('\xa0', ' ').replace('\u202f', ' ').replace('\u2009', ' ')
    text = text.strip()
    # Layer 5: strip trailing percent (it's a ratio cell, skip it)
    if text.endswith('%'):
        return None
    if text in ('-', '--', '---', '—', '–', '', 'nil', 'Nil', 'NIL', 'N/A', 'n/a', 'na', 'NA'):
        return None
    negative = text.startswith('(') and text.endswith(')')
    # Layer 5: trailing-negative format "10,229-" -> negative
    if not negative and text.endswith('-') and len(text) > 1 and text[0].isdigit():
        text = text[:-1]
        negative = True
    cleaned = re.sub(r'[(),\s₹$€£]', '', text)
    cleaned = cleaned.replace(',', '')
    # Skip pure-text cells (letters remaining after cleanup)
    if re.search(r'[a-zA-Z]', cleaned):
        return None
    try:
        val = float(cleaned)
        return -val if negative else val
    except ValueError:
        return None


def _unit_to_crores(value: Optional[float], from_unit: str) -> Optional[float]:
    if value is None:
        return None
    factors = {
        'Crores': 1.0,
        'Millions': 0.1,
        'Lakhs': 0.01,
        'Billions': 100.0,
        'Thousands': 0.0001,
    }
    return value * factors.get(from_unit, 1.0)


def _convert(value: Optional[float], from_unit: str, to_unit: str) -> Optional[float]:
    if value is None:
        return None
    in_crores = _unit_to_crores(value, from_unit)
    if in_crores is None:
        return None
    factors = {
        'Crores': 1.0,
        'Millions': 10.0,
        'Lakhs': 100.0,
        'Billions': 0.01,
        'Thousands': 10000.0,
    }
    return in_crores * factors.get(to_unit, 1.0)


# ---- Page-level helpers ------------------------------------------------------

_HEADER_ZONE = 250  # pt — Layer 1: expanded from 220


def _extract_year_from_word(text: str) -> Optional[int]:
    """
    Layer 1: Extract a 4-digit fiscal year from diverse header formats.

      "2024"          -> 2024
      "FY2024"        -> 2024
      "FY 2024"       -> 2024
      "2023-24"       -> 2024  (Indian short-form: take latter half + 2000)
      "23-24"         -> 2024
      "31.03.2024"    -> 2024
      "31/03/2024"    -> 2024
      "March 2024"    -> 2024
    Returns None if no year in 2000-2035 can be extracted.
    """
    text = text.strip()
    # Bare 4-digit year
    if re.fullmatch(r'20\d\d', text):
        yr = int(text)
        return yr if 2000 <= yr <= 2035 else None
    # FY prefix: FY2024 or FY 2024
    m = re.fullmatch(r'FY\s*(20\d\d)', text, re.IGNORECASE)
    if m:
        yr = int(m.group(1))
        return yr if 2000 <= yr <= 2035 else None
    # Indian short-form: "2023-24" or "23-24"
    m = re.fullmatch(r'(?:20)?(\d\d)[/-](\d\d)', text)
    if m:
        y2 = int(m.group(2))
        yr = 2000 + y2 if y2 < 50 else 1900 + y2
        return yr if 2000 <= yr <= 2035 else None
    # Embedded 4-digit year in a date string like "31.03.2024" or "March 2024"
    m = re.search(r'\b(20\d\d)\b', text)
    if m:
        yr = int(m.group(1))
        return yr if 2000 <= yr <= 2035 else None
    return None


def _detect_unit(words: List[dict]) -> str:
    header_text = ' '.join(w['text'] for w in words if w['top'] < 180).lower()
    if 'million' in header_text:
        return 'Millions'
    if 'billion' in header_text:
        return 'Billions'
    if 'lakh' in header_text:
        return 'Lakhs'
    if 'thousand' in header_text:
        return 'Thousands'
    return 'Crores'


def _detect_columns(words: List[dict]) -> Optional[Tuple[float, float, float]]:
    """
    Layer 1: Find (label_max_x, col1_right_x, col2_right_x) from year header words.
    Handles FY2024, 2023-24, 31.03.2024, March 2024 formats.
    Header zone expanded to 250pt. Label margin is dynamic.
    """
    year_words = []
    for w in words:
        if w['top'] > _HEADER_ZONE:
            continue
        yr = _extract_year_from_word(w['text'])
        if yr is not None:
            year_words.append(w)

    if not year_words:
        return None

    # Fix 1B: dedup by x1 position — collapse words within 20px of each other
    year_words.sort(key=lambda w: w['x1'])
    deduped: List[dict] = []
    for w in year_words:
        if not deduped or abs(w['x1'] - deduped[-1]['x1']) > 20:
            deduped.append(w)
    year_words = deduped

    if len(year_words) >= 2:
        col1_right = year_words[-2]['x1']
        col2_right = year_words[-1]['x1']
    else:
        col1_right = year_words[-1]['x1']
        col2_right = col1_right

    # Fix 1B: label_max uses col1_right as anchor (more stable than min_year_x0)
    label_max = max(col1_right - 80, col1_right * 0.45)
    return label_max, col1_right, col2_right


def _extract_years_from_header(words: List[dict]) -> Tuple[Optional[int], Optional[int]]:
    """Layer 1: Extract 1 or 2 fiscal years from header, handling all formats."""
    year_entries = []
    for w in words:
        if w['top'] > _HEADER_ZONE:
            continue
        yr = _extract_year_from_word(w['text'])
        if yr is not None:
            year_entries.append((w['x1'], yr))
    year_entries.sort(key=lambda x: x[0])
    years = [yr for _, yr in year_entries]
    y1 = years[-2] if len(years) >= 2 else (years[0] if years else None)
    y2 = years[-1] if len(years) >= 1 else None
    return y1, y2


def _group_rows(words: List[dict], label_max: float,
                col1_right: float, col2_right: float,
                tolerance: float = 3.5) -> List[dict]:
    """
    Group words into rows by vertical position, assign to label / col1 / col2.
    Tolerances are generous to handle slight PDF rendering offsets.
    """
    if not words:
        return []

    words = sorted(words, key=lambda w: (round(w['top'] / tolerance), w['x0']))

    rows: List[dict] = []
    current_top: Optional[float] = None
    current_row: dict = {"label_parts": [], "raw1": None, "raw2": None}

    def flush():
        nonlocal current_row
        if current_row["label_parts"] or current_row["raw1"] or current_row["raw2"]:
            rows.append(current_row)
        current_row = {"label_parts": [], "raw1": None, "raw2": None}

    col_tol = 28  # px tolerance for right-edge alignment

    for w in words:
        top = w['top']
        if current_top is None or abs(top - current_top) > tolerance:
            flush()
            current_top = top
        x0 = w['x0']
        x1 = w['x1']
        if x0 < label_max:
            current_row["label_parts"].append(w['text'])
        elif abs(x1 - col1_right) <= col_tol:
            current_row["raw1"] = w['text']
        elif abs(x1 - col2_right) <= col_tol:
            current_row["raw2"] = w['text']
        # else: notes / reference column — ignore

    flush()

    result = []
    for r in rows:
        label = _clean_label(' '.join(r['label_parts']))
        if not label and not r['raw1'] and not r['raw2']:
            continue
        result.append({"label": label, "raw1": r['raw1'], "raw2": r['raw2']})
    return result


def _clean_label(label: str) -> str:
    label = re.sub(r'(?<!\w)([A-Z]) ([a-z])', r'\1\2', label)
    label = re.sub(r'\s+', ' ', label).strip()
    label = re.sub(r'^\([a-z0-9ivxIVX]+\)\s*', '', label)
    label = re.sub(r'^[ivxIVX]+\.\s*', '', label)
    return label


# ---- Page quality scoring ---------------------------------------------------

def _is_real_statement_page(text: str, words: List[dict]) -> bool:
    """
    Return True only if this page looks like an actual financial statement table,
    not a TOC, footnote, or auditor page that merely mentions statement keywords.

    Criteria:
    - Has at least 1 standalone year word (20XX) in the top 220pt — i.e. the year
      is a column header, not buried inside a long sentence like
      "...for the years ended December 31, 2023, 2022 and 2021"
    - Has at least 10 numeric values (actual table data, not just page numbers)
    - Numeric values spread across at least 2 distinct x-columns
    - The ratio of numeric words to total words is reasonable (>5%) — TOC pages
      have very few numbers relative to their text
    """
    # TOC/index page check: reject pages whose first 400 chars contain an index header.
    # Colgate-style 10-Ks have a dedicated "Index to Financial Statements" page that
    # lists every statement title — these pass keyword matching but are NOT real tables.
    header_400 = text[:400].lower()
    if re.search(r'index to (financial|consolidated)|financial statements? index', header_400):
        return False

    # Layer 1: Year words in header zone — use _extract_year_from_word for all formats
    year_words_raw = [w for w in words if _extract_year_from_word(w['text']) is not None and w['top'] < _HEADER_ZONE]
    if not year_words_raw:
        return False

    # Check that at least one year word is a standalone column header:
    # it should have no adjacent text words within ~30pt horizontally that form a date phrase
    has_standalone_year = False
    for yw in year_words_raw:
        nearby = [w for w in words
                  if w is not yw
                  and abs(w['top'] - yw['top']) < 8
                  and abs(w['x0'] - yw['x1']) < 35]
        nearby_text = ' '.join(w['text'].lower() for w in nearby)
        # If surrounded by date words like "and", "december", "31", it's a sentence
        if not re.search(r'\b(december|january|march|june|and|ended)\b', nearby_text):
            has_standalone_year = True
            break
    if not has_standalone_year:
        return False

    # Must have substantial numeric data (not just page numbers 1-200)
    numeric_words = [
        w for w in words
        if _parse_number(w['text']) is not None
        and abs(_parse_number(w['text'])) > 1.0  # type: ignore[arg-type]
        and w['top'] > 100  # skip header area
    ]
    if len(numeric_words) < 10:
        return False

    # Numeric values must span at least 2 distinct x-columns (columnar table)
    x_buckets = sorted(set(round(w['x1'] / 20) * 20 for w in numeric_words))
    if len(x_buckets) < 2:
        return False

    # Ratio check: TOC/auditor pages have many words but few numbers
    total_words = len([w for w in words if w['top'] > 100])
    if total_words > 0 and len(numeric_words) / total_words < 0.04:
        return False

    return True


# ---- Page scanner -----------------------------------------------------------

# Statement header patterns — anchored/restricted to avoid matching footnotes.
# Key: use word boundaries and require the pattern to be a PAGE TITLE, not
# just a phrase embedded in prose. We enforce this by checking the pattern
# appears in the first 300 characters of the page text (the header area).
_STMT_HEADER_PATTERNS = {
    "pl": [
        r"statement of profit and loss",
        r"profit and loss account",
        r"statement of profit & loss",
        r"profit & loss account",
        r"consolidated statements? of (income|operations|earnings)",
        r"statements? of (income|operations|earnings)",
        r"income statement",
        r"profit and loss statement",
    ],
    "bs": [
        r"balance sheet",
        r"statement of financial position",
        r"consolidated balance sheet",
    ],
    "cf": [
        r"statement of cash flows?",
        r"cash flow statement",
        r"consolidated statements? of cash flows?",
    ],
}

_SCOPE_PATTERNS = {
    "consolidated": [r"consolidated"],
    "standalone":   [r"standalone", r"separate"],
}


def _page_matches_header(page_text: str, patterns: List[str]) -> bool:
    """
    Check if any pattern matches within the FIRST 400 characters of the page
    (the title/header zone). This prevents footnotes from matching.
    """
    header_zone = page_text[:400].lower()
    return any(re.search(p, header_zone) for p in patterns)


def scan_for_statement_pages(pdf, target_years: Optional[List[int]] = None
                             ) -> Dict[str, List[int]]:
    """
    Returns dict: statement_type -> list of 1-based page numbers.
    Prefers consolidated over standalone.
    Only returns pages that pass _is_real_statement_page quality gate.
    """
    results: Dict[str, Dict[str, List[int]]] = {
        "consolidated": {"pl": [], "bs": [], "cf": []},
        "standalone":   {"pl": [], "bs": [], "cf": []},
    }
    page_years: Dict[int, List[int]] = {}

    for i, page in enumerate(pdf.pages):
        text = page.extract_text() or ""
        pg_num = i + 1

        # Must have real numbers
        if not re.search(r'\d{3,}', text):
            continue

        words = page.extract_words() or []
        hdr_words = [w for w in words if w['top'] < _HEADER_ZONE]
        yrs = [_extract_year_from_word(w['text']) for w in hdr_words]
        yrs = [y for y in yrs if y is not None]
        page_years[pg_num] = list(set(yrs))

        # Check statement type — pattern must appear in header zone only
        matched_stmt = None
        matched_count = 0
        for stmt, pats in _STMT_HEADER_PATTERNS.items():
            if _page_matches_header(text, pats):
                if matched_stmt is None:
                    matched_stmt = stmt
                matched_count += 1
        if matched_stmt is None:
            continue

        # TOC guard: a real statement page mentions ONE type in its header.
        # A listing/index page mentions all three (IS + BS + CF) — reject it.
        if matched_count >= 2:
            log.debug("Page %d: %d statement types in header — likely TOC/index, skipping.", pg_num, matched_count)
            continue

        # Quality gate: must look like an actual table, not a footnote
        if not _is_real_statement_page(text, words):
            continue

        # Determine scope; default to standalone
        scope = "standalone"
        for sc, pats in _SCOPE_PATTERNS.items():
            if any(re.search(p, text[:600].lower()) for p in pats):
                scope = sc
                break

        results[scope][matched_stmt].append(pg_num)

    def _filter_by_years(pages: List[int]) -> List[int]:
        if not target_years:
            return pages
        kept = [p for p in pages if any(y in target_years for y in page_years.get(p, []))]
        # If year filtering drops everything, return unfiltered (year may be in body not header)
        return kept if kept else pages

    def _is_continuation_candidate(pg: int, stmt_type: str) -> bool:
        """True if page pg could be a continuation of stmt_type (not a different statement start)."""
        if pg < 1 or pg > len(pdf.pages):
            return False
        pg_text = pdf.pages[pg - 1].extract_text() or ""
        pg_words = pdf.pages[pg - 1].extract_words() or []
        is_other_stmt = any(
            _page_matches_header(pg_text, _STMT_HEADER_PATTERNS[s])
            for s in _STMT_HEADER_PATTERNS if s != stmt_type
        )
        if is_other_stmt:
            return False
        same_header = _page_matches_header(pg_text, _STMT_HEADER_PATTERNS.get(stmt_type, []))
        return same_header or _is_real_statement_page(pg_text, pg_words)

    def _add_continuation(pages: List[int], stmt_type: str) -> List[int]:
        """
        Include adjacent pages (before and after each matched page) that are
        continuations of the same statement. This handles multi-page statements
        where the page scanner only picked up page N but page N-1 or N+1 also
        belongs to the same table.
        """
        expanded = set(pages)
        for p in sorted(pages):
            # Look forward up to 3 pages
            for nxt in range(p + 1, min(p + 4, len(pdf.pages) + 1)):
                if nxt in expanded:
                    continue
                if _is_continuation_candidate(nxt, stmt_type):
                    expanded.add(nxt)
                else:
                    break  # stop at first non-continuation
            # Look backward 1 page (catches case where scanner found page N but N-1 was the real start)
            prev = p - 1
            if prev >= 1 and prev not in expanded and _is_continuation_candidate(prev, stmt_type):
                expanded.add(prev)
        return sorted(expanded)

    final: Dict[str, List[int]] = {}
    for stmt in ("pl", "bs", "cf"):
        pages = results["consolidated"][stmt] or results["standalone"][stmt]
        if not pages:
            continue
        pages = _filter_by_years(pages)
        pages = _add_continuation(pages, stmt)
        final[stmt] = pages[:5]  # up to 5 pages per statement

    return final


# ---- Layer 2: Table-based fallback extractor --------------------------------

def _extract_via_tables(page) -> List[dict]:
    """
    Layer 2: Use pdfplumber's built-in table detector as fallback when
    word-position grouping returns 0 rows (unusual layouts, merged cells).
    Returns rows in the same format as _group_rows.
    """
    try:
        tables = page.extract_tables()
    except Exception:
        return []
    if not tables:
        return []

    rows: List[dict] = []
    for table in tables:
        for row in table:
            if not row or all(c is None for c in row):
                continue
            cells = [(c.strip() if c else '') for c in row]
            # First cell that can't be parsed as a number is the label
            label = ''
            values: List[Optional[str]] = []
            for cell in cells:
                if not label and cell and _parse_number(cell) is None:
                    label = cell
                elif cell:
                    values.append(cell)
            if label or values:
                rows.append({
                    'label': _clean_label(label),
                    'raw1': values[0] if len(values) > 0 else None,
                    'raw2': values[1] if len(values) > 1 else None,
                })
    return rows


# ---- Multi-page table extractor ---------------------------------------------

def extract_table_from_pages(pdf, page_nums: List[int]) -> Tuple[RawTable, str, int, int]:
    """
    Extract rows from one or more pages of the same statement.
    Returns (rows, detected_unit, year1, year2).
    """
    all_rows: RawTable = []
    detected_unit = "Crores"
    year1: Optional[int] = None
    year2: Optional[int] = None
    label_max: float = 0
    col1_right: float = 0
    col2_right: float = 0

    for pg_num in page_nums:
        page = pdf.pages[pg_num - 1]
        words = page.extract_words(keep_blank_chars=False, x_tolerance=2, y_tolerance=3)
        if not words:
            continue

        col_info = _detect_columns(words)
        if col_info is not None:
            new_label_max, new_col1, new_col2 = col_info
            if year1 is None:
                detected_unit = _detect_unit(words)
                label_max, col1_right, col2_right = new_label_max, new_col1, new_col2
                y1, y2 = _extract_years_from_header(words)
                year1 = y1
                year2 = y2
            else:
                # Continuation: update columns but keep unit from page 1
                label_max, col1_right, col2_right = new_label_max, new_col1, new_col2
        elif year1 is None:
            log.warning(f"[LocalPDF] Could not detect columns on page {pg_num} — skipping")
            continue

        # Skip header area on continuation pages
        data_words = [w for w in words if w['top'] > 165] if all_rows else words
        rows = _group_rows(data_words, label_max, col1_right, col2_right)

        # Layer 2: if word-position grouping yielded nothing, try pdfplumber table detector
        if not rows:
            log.info(f"[LocalPDF] Page {pg_num}: word-position extraction returned 0 rows — trying table fallback")
            rows = _extract_via_tables(page)
            if rows:
                log.info(f"[LocalPDF] Page {pg_num}: table fallback yielded {len(rows)} rows")

        all_rows.extend(rows)

    return all_rows, detected_unit, year1 or 0, year2 or 0


# ---- Field pattern helpers --------------------------------------------------

def _norm(label: str) -> str:
    return re.sub(r'[^a-z0-9 ]', ' ', label.lower())


def _match(label: str, patterns: List[str]) -> bool:
    n = _norm(label)
    return any(re.search(p, n) for p in patterns)


def _first(rows: RawTable, patterns: List[str],
           from_unit: str, to_unit: str) -> Optional[float]:
    for r in rows:
        if r['label'] and _match(r['label'], patterns):
            val = _convert(_parse_number(r['raw1']), from_unit, to_unit)
            if val is not None:
                return val
    return None


def _sum_all_matching(rows: RawTable, pattern_groups: List[List[str]],
                      from_unit: str, to_unit: str) -> Optional[float]:
    """
    For each group of patterns, find the FIRST matching row and take its value.
    Returns the sum of all found values (taking absolute value since cost lines
    may appear as positive or negative). Returns None if no group matched.

    Used for power sector COGS where costs are split across multiple P&L lines:
      Cost of Power Purchased + Cost of Fuel + Raw Materials Consumed
    """
    total = 0.0
    any_found = False
    for pats in pattern_groups:
        val = _first(rows, pats, from_unit, to_unit)
        if val is not None:
            total += abs(val)
            any_found = True
    return round(total, 2) if any_found else None


def _first2(rows: RawTable, patterns: List[str],
            from_unit: str, to_unit: str) -> Tuple[Optional[float], Optional[float]]:
    for r in rows:
        if r['label'] and _match(r['label'], patterns):
            v1 = _convert(_parse_number(r['raw1']), from_unit, to_unit)
            v2 = _convert(_parse_number(r['raw2']), from_unit, to_unit)
            return v1, v2
    return None, None


# ---- Income Statement mapper ------------------------------------------------

_IS_FIELDS: Dict[str, List[str]] = {
    "revenue": [
        # Indian formats
        r"revenue from operations",
        r"revenues from operations",
        r"net sales",
        r"net revenue",
        r"total revenue",
        r"total net revenue",
        r"revenues",
        r"^revenue$",
        r"turnover",
        r"net turnover",
        r"gross revenue",
        r"sales revenue",
        r"income from operations",
        r"total income from operations",
        r"total net sales",
        r"net sales and revenues",
        r"operating revenue",
        r"total operating revenue",
        r"net operating revenue",
        r"revenue from contracts? with customers",
        r"revenue from customers",
        r"revenue from sale of products",
        r"revenue from sale of services",
        r"revenue from sale",
        r"revenue from product",
        r"sale of products",
        r"sale of services",
        # US / international formats
        r"^sales$",
        r"total sales",
        r"product sales",
        r"service revenue",
        r"total revenues",
        r"net revenues",
        r"sales, net",
        r"net sales revenue",
    ],
    "other_income": [
        r"other income",
        r"other operating income",
        r"other revenue",
        r"non.operating income",
    ],
    "cost_of_goods_sold": [
        # IT/service company cost of revenue first (avoid matching tiny incidental costs)
        r"cost of revenue",
        r"cost of services",
        r"subcontracting",
        # Manufacturing / FMCG formats
        r"cost of materials consumed",
        r"cost of goods sold",
        r"cost of sales",
        r"cost of products sold",
        r"raw material",
        r"cost of material",
        r"direct cost",
    ],
    # Power sector: COGS = Cost of Power + Cost of Fuel + Raw Materials (3 separate P&L lines)
    # These are matched individually and summed in map_income_statement when no direct COGS line exists.
    "power_purchased_cost": [
        r"cost of power",
        r"power purchase cost",
        r"cost of power purchased",
        r"power purchased",
        r"purchase of power",
        r"energy purchased",
    ],
    "fuel_cost": [
        r"cost of fuel",
        r"fuel cost",
        r"fuel and oil",
        r"fuel.*oil.*consumed",
    ],
    "raw_material_consumed": [
        r"raw material.*consumed",
        r"raw materials consumed",
        r"consumption of raw material",
        r"material.*consumed",
    ],
    "purchases_trading": [
        r"purchases of stock.in.trade",
        r"purchases of traded goods",
        r"purchase of stock",
        r"trading purchases",
    ],
    "changes_in_inventory": [
        r"changes in inventor",
        r"change in stock",
        r"increase.decrease in inventor",
        r"(increase) decrease in inventor",
    ],
    "employee_expenses": [
        r"employee benefit",
        r"employee cost",
        r"staff cost",
        r"remuneration",
        r"personnel expense",
        r"salaries and wages",
        r"compensation and benefits",
        r"labor and related",
    ],
    "finance_costs": [
        r"finance cost",
        r"finance charges",
        r"interest expense",
        r"financial cost",
        r"interest and bank charges",
        r"net interest expense",
    ],
    "depreciation_amortization": [
        r"depreciation and amortis",
        r"depreciation and amortiz",
        r"depreciation.*amortization",
        r"depreciation depletion",
        r"amortization and depreciation",
        r"depreciation.*depletion.*amortiz",
        r"^depreciation$",
    ],
    "other_expenses": [
        r"other expense",
        r"other operating expense",
        r"general.*administrative",
        r"selling.*general.*administrative",
        r"selling.*marketing",
        r"distribution expense",
        r"administrative expense",
    ],
    "total_expenses": [
        r"total expense",
        r"total operating expense",
        r"total costs and expense",
    ],
    "gross_profit": [
        r"gross profit",
        r"gross margin",
        r"gross income",
    ],
    "ebitda": [
        r"\bebitda\b",
        r"earnings before interest.*tax.*depreciation",
    ],
    "profit_before_tax": [
        # NOTE: Do NOT match "before exceptional items" — that is Line VII/VIII in Ind AS P&Ls
        # which EXCLUDES exceptional items. Financial models use the line AFTER exceptional items
        # (typically labelled "Profit Before Tax" or "Profit/(Loss) Before Tax").
        # Example: Tata Power FY25 Line VIII = 6,441.67 (before exceptional),
        #          Line IX = 6,319.62 (after exceptional, the correct PBT).
        #
        # The "/" in "Profit/(Loss) Before Tax" normalises to a space, so the regex sees
        # "profit  loss  before tax" — must use ".*" between "profit" and "before tax".
        r"profit.*before tax for the year",
        r"profit.*before tax for the period",
        r"profit.*before tax from continuing",   # catches "Profit/(Loss) before tax from Continuing Operations"
        r"profit.*before tax(?!.*exceptional|.*discontinu)",  # general: "Profit/(Loss) Before Tax" but not "before exceptional" or "discontinued"
        r"profit before tax",                   # exact: no "/" present
        r"profit.*before.*income tax",
        r"earnings before tax",
        r"income before.*tax",
        r"profit before income tax",
        r"\bpbt\b",
        r"\bebt\b",
        r"income before provision",
    ],
    "tax_expense": [
        r"tax expense",
        r"income tax expense",
        r"provision for.*tax",
        r"income tax provision",
        r"total tax",
        r"total income tax",
    ],
    "current_tax":  [r"current tax"],
    "deferred_tax": [r"deferred tax"],
    "pat": [
        # NOTE: "total comprehensive income" is intentionally excluded.
        # Under Ind AS / IFRS, TCI = PAT + OCI (FX, actuarial gains, etc.)
        # Using TCI overstates earnings by 6-11% (the OCI amount).
        #
        # PRIORITY 1: Owners-only attribution lines (most precise — excludes NCI automatically).
        # Tata Power P&L has "Profit/(Loss) for the year attributable to: - Equity holders of the Company"
        # which is a standalone row labeled "- Equity holders of the Company".
        r"equity holders of the company",
        r"owners of the company",
        r"attributable.*equity holder",
        r"attributable.*owner.*company",
        # PRIORITY 2: Standard PAT patterns with negative lookahead for NCI/minority rows.
        r"profit for the year(?!.*non.controlling|.*minority)",
        r"profit after tax(?!.*non.controlling|.*minority)",
        r"net profit(?!.*non.controlling|.*minority)",
        r"net profit for the year",
        r"profit for the period(?!.*non.controlling|.*minority)",
        r"profit for period",
        r"profit \(?loss\)? for the year(?!.*non.controlling|.*minority)",
        r"profit \(?loss\)? after tax",
        r"^net income$",
        r"net income for the year(?!.*non.controlling|.*minority)",
        r"net income for the period(?!.*non.controlling|.*minority)",
        r"net income including noncontrolling",
        r"net earnings(?!.*non.controlling|.*minority)",
        r"net earnings for the year",
        r"earnings for the year",
        r"profit attributable(?!.*non.controlling|.*minority)",
        r"net income attributable to.*company|net income attributable to.*parent|net income attributable to.*shareholders",
        r"net profit after tax",
        r"profit after tax.*before",  # "PAT before exceptional"
    ],
    "eps_basic": [
        r"basic.*earnings per share",
        r"basic.*eps",
        r"earnings per share.*basic",
        r"earnings per equity share.*basic",
    ],
    "eps_diluted": [
        r"diluted.*earnings per share",
        r"diluted.*eps",
        r"earnings per share.*diluted",
        r"earnings per equity share.*diluted",
        r"basic and diluted.*earnings per share",
        r"basic and diluted.*eps",
    ],
    "shares_outstanding": [
        r"weighted average number of equity shares",
        r"weighted average.*shares",
        r"weighted average number of shares",
        r"shares outstanding",
        r"number of equity shares",
    ],
    "dividends_per_share": [
        r"dividend per share",
        r"dividend per equity share",
        r"dividends per share",
        r"interim dividend per share",
        r"final dividend per share",
    ],
}


def map_income_statement(rows: RawTable, from_unit: str, to_unit: str,
                         fiscal_year: int) -> IncomeStatement:
    g = lambda *pats: _first(rows, list(pats), from_unit, to_unit)

    labels = [r['label'] for r in rows if r['label']]
    log.info(f"[LocalPDF] P&L row labels (fy={fiscal_year}): {labels}")

    revenue      = g(*_IS_FIELDS["revenue"])
    other_income = g(*_IS_FIELDS["other_income"])

    # Power sector COGS detection: check for "Cost of Power Purchased" FIRST.
    # If found, this is a power utility P&L where COGS = Power + Fuel + Raw Materials
    # (three separate line items, no aggregate "Cost of Goods Sold" line exists).
    # Priority: power-sector sum > generic COGS pattern (avoids picking up raw material
    # alone which is only the smallest component of total cost).
    _power_cost = _first(rows, _IS_FIELDS["power_purchased_cost"], from_unit, to_unit)
    if _power_cost is not None:
        _fuel_cost  = _first(rows, _IS_FIELDS["fuel_cost"], from_unit, to_unit)
        _raw_mat    = _first(rows, _IS_FIELDS["raw_material_consumed"], from_unit, to_unit)
        cogs = abs(_power_cost) + abs(_fuel_cost or 0) + abs(_raw_mat or 0)
        log.info(f"[LocalPDF] Power sector COGS: power={_power_cost:.0f} + fuel={_fuel_cost} + raw_mat={_raw_mat} = {cogs:.0f}")
    else:
        cogs = g(*_IS_FIELDS["cost_of_goods_sold"])

    purchases    = g(*_IS_FIELDS["purchases_trading"])
    inv_chg      = g(*_IS_FIELDS["changes_in_inventory"])
    employee     = g(*_IS_FIELDS["employee_expenses"])
    finance      = g(*_IS_FIELDS["finance_costs"])
    depn         = g(*_IS_FIELDS["depreciation_amortization"])
    other_exp    = g(*_IS_FIELDS["other_expenses"])
    total_exp    = g(*_IS_FIELDS["total_expenses"])
    gross_profit = g(*_IS_FIELDS["gross_profit"])
    pbt          = g(*_IS_FIELDS["profit_before_tax"])
    tax          = g(*_IS_FIELDS["tax_expense"])

    # PAT — two-pass to avoid "Share of Net Profit of Associates" (793 Cr) being matched
    # by the generic "net profit" pattern before the equity-holders attribution row (3,971 Cr).
    # _first() iterates rows in order and returns the first row matching ANY pattern.
    # Since "Share of Net Profit of Associates" (P&L line VII) appears before
    # "- Equity holders of the Company" (attribution table on next page), we must first
    # attempt equity-holders patterns alone, then fall back to general patterns.
    #
    # Pass 1: Equity-holders-only attribution lines (precise, excludes NCI).
    pat = _first(rows, [
        r"equity holders of the company",
        r"owners of the company",
        r"attributable.*equity holder",
        r"attributable.*owner.*company",
    ], from_unit, to_unit)
    # Pass 2: Standard PAT patterns, with extra exclusions for associates/JV/equity-method lines.
    if pat is None:
        pat = _first(rows, [
            r"profit for the year(?!.*non.controlling|.*minority|.*associate|.*joint|.*equity method)",
            r"profit after tax(?!.*non.controlling|.*minority)",
            r"net profit(?!.*non.controlling|.*minority|.*associate|.*joint|.*equity method)",
            r"net profit for the year",
            r"net profit after tax",
            r"profit \(?loss\)? for the year(?!.*non.controlling|.*minority|.*associate|.*joint)",
            r"profit \(?loss\)? after tax",
            r"profit for the period(?!.*non.controlling|.*minority)",
            r"profit for period",
            r"net income for the year(?!.*non.controlling|.*minority)",
            r"net income for the period(?!.*non.controlling|.*minority)",
            r"^net income$",
            r"net income including noncontrolling",
            r"net earnings(?!.*non.controlling|.*minority)",
            r"net earnings for the year",
            r"earnings for the year",
            r"profit attributable(?!.*non.controlling|.*minority)",
            r"net income attributable to.*company|net income attributable to.*parent|net income attributable to.*shareholders",
            r"profit after tax.*before",
            r"\bpat\b",
        ], from_unit, to_unit)
    eps_basic    = g(*_IS_FIELDS["eps_basic"])
    eps_diluted  = g(*_IS_FIELDS["eps_diluted"])
    shares_out   = g(*_IS_FIELDS["shares_outstanding"])
    dps          = g(*_IS_FIELDS["dividends_per_share"])

    # Fix 1G: PAT sanity check — if pat is None or diverges >30% from PBT-Tax, derive
    if pbt is not None and tax is not None:
        derived_pat = pbt - tax
        if pat is None:
            pat = derived_pat
            log.info(f"[LocalPDF] PAT derived from PBT-Tax: {pat}")
        elif abs(pbt) > 0 and abs(pat - derived_pat) / abs(pbt) > 0.30:
            log.warning(f"[LocalPDF] PAT sanity fail: extracted={pat:.0f}, PBT-Tax={derived_pat:.0f} (>30% diff) — using PBT-Tax")
            pat = derived_pat

    # Derived: revenue from gross profit + COGS when revenue line is missing
    # (common in US reports where the revenue row is on a prior page)
    if revenue is None and gross_profit is not None and cogs is not None:
        revenue = gross_profit + abs(cogs)
        log.info(f"[LocalPDF] Revenue derived from GrossProfit+COGS: {revenue}")

    # Derived: gross profit if not directly available
    if gross_profit is None and revenue is not None:
        deductions = sum(x for x in [cogs, purchases, inv_chg] if x is not None)
        if deductions:
            gross_profit = revenue - deductions

    # Derived: total_income = revenue + other_income (e.g. TCS "TOTAL INCOME" line)
    total_income: Optional[float] = None
    if revenue is not None:
        total_income = revenue + (other_income or 0.0)

    # Derived: total_operating_expenses from extracted total_expenses row
    total_opex: Optional[float] = total_exp

    # Derived: EBITDA bottom-up
    ebitda: Optional[float] = None
    if pbt is not None:
        add_backs = sum(x for x in [finance, depn] if x is not None)
        if add_backs:
            ebitda = pbt + add_backs

    # Derived: EBIT
    ebit: Optional[float] = None
    if ebitda is not None and depn is not None:
        ebit = ebitda - depn

    # Derived: effective tax rate
    effective_tax_rate: Optional[float] = None
    if tax is not None and pbt is not None and pbt != 0:
        effective_tax_rate = round(tax / pbt, 4)

    # Normalise shares_outstanding to millions.
    # Reports express shares in various units:
    #   > 1,000,000  -> raw count (e.g. 3,618,087,518) -> divide by 1,000,000
    #   100 - 1,000,000 -> Lakhs                        -> divide by 100
    #   < 100        -> already in millions, keep as-is
    if shares_out is not None:
        if shares_out > 1_000_000:
            shares_out = round(shares_out / 1_000_000, 2)
        elif shares_out > 100:
            shares_out = round(shares_out / 100, 2)

    # Confidence: penalise if key fields missing
    conf = 0.92
    if revenue is None:
        conf -= 0.25
    if pat is None:
        conf -= 0.10
    if pbt is None:
        conf -= 0.05

    return IncomeStatement(
        fiscal_year=fiscal_year,
        revenue=revenue,
        other_income=other_income,
        total_income=total_income,
        gross_profit=gross_profit,
        cogs=cogs,
        employee_expenses=employee,
        total_operating_expenses=total_opex,
        depreciation_amortization=depn,
        ebitda=ebitda,
        ebit=ebit,
        interest_expense=finance,
        other_operating_expenses=other_exp,
        pbt=pbt,
        tax_expense=tax,
        effective_tax_rate=effective_tax_rate,
        pat=pat,
        shares_outstanding=shares_out,
        eps_basic=eps_basic,
        eps_diluted=eps_diluted,
        dividends_per_share=dps,
        extraction_confidence=round(conf, 3),
    )


# ---- Balance Sheet mapper ---------------------------------------------------

def map_balance_sheet(rows: RawTable, from_unit: str, to_unit: str,
                      fiscal_year: int) -> BalanceSheet:
    """Section-aware BS mapper. Tracks current section to disambiguate borrowings."""

    section = "unknown"
    vals_by_section: Dict[str, Dict[str, Optional[float]]] = {
        "nc_assets": {}, "curr_assets": {}, "assets": {},
        "nc_liab": {}, "curr_liab": {}, "equity": {}, "unknown": {}
    }
    vals_flat: Dict[str, Optional[float]] = {}

    for r in rows:
        lbl = r['label']
        if not lbl:
            continue
        n = _norm(lbl)
        v = _convert(_parse_number(r['raw1']), from_unit, to_unit)

        # Layer 4: Update section tracker — fuzzy matching for diverse BS header formats.
        # Order matters — more specific first.
        if re.search(r'non.current asset|long.term asset|fixed asset', n):
            section = "nc_assets"
        elif re.search(r'current asset', n) and 'non' not in n:
            section = "curr_assets"
        elif re.fullmatch(r'(total )?assets', n.strip()):
            section = "assets"
        elif re.search(r'non.current liabilit|long.term liabilit', n):
            section = "nc_liab"
        elif re.search(r'current liabilit|short.term liabilit', n) and 'non' not in n:
            section = "curr_liab"
        elif re.search(r'\bequity\b|\bshareholder\b|shareholder.*equity|stockholder.*equity|owners.*equity', n) and not re.search(r'liabilit', n):
            section = "equity"
        elif re.search(r'liabilit.*equity|equity.*liabilit|sources of fund', n):
            # "Equity and Liabilities" — this is the start of the L+E side
            section = "curr_liab"  # default; specific rows will update per-section

        vals_by_section[section][n] = v
        # Also store in "assets" bucket for backwards-compatible g() calls
        if section in ("nc_assets", "curr_assets"):
            vals_by_section["assets"][n] = v
        vals_flat[n] = v

    def g(*patterns: str) -> Optional[float]:
        for pat in patterns:
            for key, val in vals_flat.items():
                if re.search(pat, key) and val is not None:
                    return val
        return None

    def g_sec(sec: str, *patterns: str) -> Optional[float]:
        for pat in patterns:
            for key, val in vals_by_section.get(sec, {}).items():
                if re.search(pat, key) and val is not None:
                    return val
        return None

    def g_max(*patterns: str) -> Optional[float]:
        """Return the largest matching value across all sections (useful when a
        label appears in both current and non-current, e.g. 'billed' receivables)."""
        best: Optional[float] = None
        for pat in patterns:
            for val in vals_flat.values():
                if val is not None:
                    pass  # need key
        # Re-iterate with key
        for pat in patterns:
            for key, val in vals_flat.items():
                if re.search(pat, key) and val is not None:
                    if best is None or val > best:
                        best = val
        return best

    # Assets
    ppe             = g(r"property.*plant.*equipment", r"property and equipment",
                        r"tangible asset", r"fixed asset", r"net property")
    cwip            = g(r"capital work.in.progress", r"cwip", r"construction in progress")
    goodwill        = g(r"\bgoodwill\b")
    intangibles     = g(r"other intangible", r"intangible asset", r"intangibles, net")
    rou             = g(r"right.of.use", r"rou asset", r"operating lease.*right")
    nc_invest       = g(r"non.current.*investment", r"long.term investment",
                        r"financial asset.*investment")
    dta             = g(r"deferred tax asset")
    other_nc_assets = g(r"other non.current asset", r"other long.term asset")
    total_nc_assets = g(r"total non.current asset", r"total long.term asset")
    inventories     = g(r"\binventor", r"\bstock\b")
    # Trade receivables: many Indian reports use "Trade receivables" as a header
    # with no value, and actual values in "Billed" / "Unbilled" sub-rows.
    # Use section-aware lookup to prefer current over non-current billed amounts.
    receivables = g_sec("curr_assets",
                        r"trade receivable", r"accounts receivable", r"debtor",
                        r"receivables, net", r"\bbilled\b")
    if receivables is None:
        # Fallback: take the largest "billed" value (current billed >> non-current)
        receivables = g_max(r"trade receivable", r"accounts receivable",
                            r"debtor", r"receivables, net")
    cash            = g(r"cash and cash equivalent", r"cash and short.term investment",
                        r"cash, cash equivalent")
    bank_bal        = g(r"other bank balance", r"bank balance other")
    curr_invest     = g_sec("curr_assets",
                            r"current investment", r"short.term investment",
                            r"marketable securities", r"short.term marketable",
                            r"^investment")
    if curr_invest is None:
        curr_invest = g(r"current investment", r"short.term investment",
                        r"marketable securities", r"short.term marketable")
    other_curr_ass  = g_sec("curr_assets",
                            r"other current asset", r"prepaid.*other",
                            r"other financial asset", r"unbilled revenue",
                            r"prepaid expense", r"income tax.*refundable",
                            r"other asset")
    total_curr_ass  = g(r"total current asset")
    total_assets    = g(r"total asset")
    # Ind AS / Tata Power: Regulatory Deferral Account Debit Balances shown as a
    # separate line AFTER "Total Assets" sub-total. Must be added to get true total.
    reg_deferral_debit = g(r"regulatory deferral account.*debit",
                           r"regulatory deferral.*balance.*debit",
                           r"debit.*regulatory deferral")
    if reg_deferral_debit is not None and total_assets is not None:
        total_assets = round(total_assets + abs(reg_deferral_debit), 2)
        log.info(f"[LocalPDF] Added regulatory deferral debit ({reg_deferral_debit:.0f}) to total_assets")

    # Equity
    share_capital   = g(r"equity share capital", r"share capital", r"common stock",
                        r"ordinary shares", r"paid.in capital")
    other_equity    = g(r"other equity", r"reserves and surplus", r"retained earnings",
                        r"accumulated.*deficit", r"additional paid.in",
                        r"shareholder.*equity", r"stockholder.*equity")
    # Ind AS: "Unsecured Perpetual Securities" shown separately from Other Equity on the BS
    # but are economically hybrid equity instruments — include in reserves for financial modeling.
    perpetual_sec   = g(r"unsecured perpetual", r"perpetual.*securit", r"perpetual.*bond")
    if perpetual_sec is not None:
        other_equity = (other_equity or 0) + perpetual_sec
        log.info(f"[LocalPDF] Added perpetual securities ({perpetual_sec:.0f}) to other_equity")
    nci             = g(r"non.controlling interest", r"minority interest")
    total_equity    = g(r"total equity", r"total stockholder", r"total shareholder",
                        r"total owners.*equity")

    # Liabilities (section-aware to disambiguate borrowings)
    lt_borrow    = g_sec("nc_liab", r"\bborrowing", r"long.term debt", r"long.term loan",
                         r"notes payable", r"debenture", r"bonds payable")
    st_borrow    = g_sec("curr_liab", r"\bborrowing", r"short.term debt",
                         r"current.*long.term debt", r"current portion.*debt",
                         r"short.term loan", r"commercial paper")
    lease_nc     = g_sec("nc_liab", r"lease liabilit", r"finance lease")
    lease_curr   = g_sec("curr_liab", r"lease liabilit")
    dt_liab      = g(r"deferred tax liabilit")
    other_nc_liab = g(r"other non.current liabilit", r"other long.term liabilit")
    total_nc_liab = g(r"total non.current liabilit", r"total long.term liabilit")
    trade_pay    = g(r"trade payable", r"accounts payable", r"creditor")
    other_cl     = g(r"other current liabilit", r"accrued.*liabilit",
                     r"accrued expense", r"accrued and other")
    total_cl     = g(r"total current liabilit")

    # Combine traditional borrowings with Ind AS 116 / IFRS 16 lease liabilities.
    # For asset-light companies (IT, FMCG) lease liabilities ARE the primary debt.
    lt_debt_total: Optional[float] = None
    if lt_borrow is not None or lease_nc is not None:
        lt_debt_total = (lt_borrow or 0) + (lease_nc or 0)

    st_debt_total: Optional[float] = None
    if st_borrow is not None or lease_curr is not None:
        st_debt_total = (st_borrow or 0) + (lease_curr or 0)

    # Net debt computation
    total_debt: Optional[float] = None
    if lt_debt_total is not None or st_debt_total is not None:
        total_debt = (lt_debt_total or 0) + (st_debt_total or 0)

    net_debt: Optional[float] = None
    if total_debt is not None and cash is not None:
        net_debt = total_debt - cash - (bank_bal or 0) - (curr_invest or 0)

    # Derived: total_liabilities = total_assets - total_equity
    total_liab: Optional[float] = None
    if total_assets is not None and total_equity is not None:
        total_liab = round(total_assets - total_equity, 2)

    # Confidence: penalise for missing totals
    conf = 0.92
    if total_assets is None:
        conf -= 0.10
    if total_equity is None:
        conf -= 0.05

    return BalanceSheet(
        fiscal_year=fiscal_year,
        net_fixed_assets=ppe,
        capital_wip=cwip,
        goodwill=goodwill,
        intangible_assets=intangibles,
        long_term_investments=nc_invest,
        right_of_use_assets=rou,
        deferred_tax_assets=dta,
        other_non_current_assets=other_nc_assets,
        total_non_current_assets=total_nc_assets,
        inventory=inventories,
        accounts_receivable=receivables,
        cash_and_equivalents=cash,
        short_term_investments=curr_invest or bank_bal,
        other_current_assets=other_curr_ass,
        total_current_assets=total_curr_ass,
        total_assets=total_assets,
        share_capital=share_capital,
        reserves_and_surplus=other_equity,
        minority_interest=nci,
        total_equity=total_equity,
        # Non-current liabilities (borrowings + Ind AS 116 lease liabilities combined)
        long_term_debt=lt_debt_total,
        deferred_tax_liabilities=dt_liab,
        other_non_current_liabilities=other_nc_liab,
        total_non_current_liabilities=total_nc_liab,
        # Current liabilities (borrowings + current lease liabilities combined)
        short_term_borrowings=st_debt_total,
        accounts_payable=trade_pay,
        other_current_liabilities=other_cl,
        total_current_liabilities=total_cl,
        total_liabilities=total_liab,
        total_liabilities_and_equity=((lt_debt_total or 0) + (dt_liab or 0) + (other_nc_liab or 0) + (st_debt_total or 0) + (trade_pay or 0) + (other_cl or 0) + (total_equity or 0)) or None,
        extraction_confidence=round(conf, 3),
    )


# ---- Cash Flow mapper -------------------------------------------------------

def map_cash_flow(rows: RawTable, from_unit: str, to_unit: str,
                  fiscal_year: int) -> CashFlowStatement:
    g = lambda *pats: _first(rows, list(pats), from_unit, to_unit)

    # net_income in CF context = PAT (profit for the year), not PBT
    net_income  = g(r"profit for the year", r"profit after tax", r"net profit",
                    r"net income$", r"net income for the year")
    depn        = g(r"depreciation and amortis", r"depreciation and amortiz",
                    r"depreciation.*amortization", r"^depreciation$",
                    r"depreciation depletion")
    wc_changes  = g(r"changes in working capital", r"working capital changes",
                    r"movement in working capital", r"change in operating asset",
                    r"change in trade.*receivable", r"changes in operating")
    other_adj   = g(r"other adjustment", r"other non.cash", r"unrealised.*gain.*loss",
                    r"exchange.*difference", r"other operating adjustment")
    cfo         = g(r"net cash.*from operating", r"net cash generated from operating",
                    r"net cash.*operating activit", r"net cash provided by operating",
                    r"cash flow from operation", r"net cash from operation")
    capex       = g(r"purchase of property", r"additions to.*property",
                    r"capital expenditure(?!.*service concession)",
                    r"purchase.*ppe",
                    r"acquisition.*property plant",
                    r"capital expenditures",
                    r"purchases of property",
                    r"purchase.*equipment",
                    r"property.*plant.*equipment.*purchased")
    # Power sector (Tata Power, NTPC): SCA capex is reported as a separate CF line.
    # Reference CAPEX = PPE capex + SCA capex combined.
    capex_sca   = g(r"capital expenditure.*service concession",
                    r"service concession.*capital expenditure",
                    r"expenditure.*service concession arrangement",
                    r"service concession.*payment")
    if capex is not None and capex_sca is not None:
        # Both are negative (cash outflows); sum makes capex more negative = more accurate
        capex = capex + capex_sca
        log.info(f"[LocalPDF] Added SCA capex ({capex_sca:.0f}) to capex; total={capex:.0f}")
    elif capex is None and capex_sca is not None:
        capex = capex_sca
    asset_sale  = g(r"proceeds.*sale.*property", r"proceeds from disposal",
                    r"sale of property", r"proceeds.*property.*plant")
    buy_invest  = g(r"purchase.*investment", r"acquisition.*investment",
                    r"purchase.*marketable securities",
                    r"payment.*acquisition of investment")
    sell_invest = g(r"proceeds.*sale.*investment", r"proceeds.*investment",
                    r"maturities.*marketable securities",
                    r"sale.*redemption.*investment")
    div_recv    = g(r"dividend received")
    int_recv    = g(r"interest received", r"interest income received")
    cfi         = g(r"net cash.*from investing", r"net cash used in investing",
                    r"net cash.*investing activit", r"net cash provided by investing",
                    r"cash flow from investing")
    proc_borrow = g(r"proceeds from borrowing", r"proceeds from.*debt",
                    r"proceeds from.*loan", r"proceeds from issuance.*debt",
                    r"proceeds from issue.*debenture")
    repay_borrow = g(r"repayment of borrowing", r"repayment.*loan",
                     r"repayment.*debt", r"payment.*long.term debt",
                     r"repayment.*debenture")
    div_paid    = g(r"dividend paid", r"dividends paid", r"payment.*dividend",
                    r"payment of dividend")
    int_paid    = g(r"interest paid", r"finance cost paid")
    buyback     = g(r"repurchase.*share", r"buyback", r"share repurchase",
                    r"repurchase of common", r"buy.?back of equity")
    cff         = g(r"net cash.*from financing", r"net cash used in financing",
                    r"net cash.*financing activit", r"net cash provided by financing",
                    r"cash flow from financing")
    open_cash   = g(r"cash.*beginning", r"opening.*cash", r"cash.*at.*beginning",
                    r"cash.*start of", r"cash and cash equivalent.*beginning")
    close_cash  = g(r"cash.*end", r"closing.*cash", r"cash.*at.*end",
                    r"cash.*end of year", r"cash.*end of period",
                    r"cash and cash equivalent.*end")

    # Derived: investments_net = sell_invest - buy_invest (both may be negative already)
    investments_net: Optional[float] = None
    if buy_invest is not None or sell_invest is not None:
        investments_net = (sell_invest or 0) + (buy_invest or 0)

    fcf: Optional[float] = None
    if cfo is not None and capex is not None:
        fcf = cfo + capex

    net_change: Optional[float] = None
    if open_cash is not None and close_cash is not None:
        net_change = close_cash - open_cash

    conf = 0.90
    if cfo is None:
        conf -= 0.15
    if capex is None:
        conf -= 0.05

    return CashFlowStatement(
        fiscal_year=fiscal_year,
        net_income=net_income,
        depreciation_amortization=depn,
        changes_in_working_capital=wc_changes,
        other_operating_adjustments=other_adj,
        cash_from_operations=cfo,
        capex=capex,
        proceeds_from_asset_sales=asset_sale,
        investments_net=investments_net,
        cash_from_investing=cfi,
        debt_raised=proc_borrow,
        debt_repaid=repay_borrow,
        dividends_paid=div_paid,
        share_buyback=buyback,
        cash_from_financing=cff,
        net_change_in_cash=net_change,
        opening_cash=open_cash,
        closing_cash=close_cash,
        free_cash_flow=fcf,
        extraction_confidence=round(conf, 3),
    )


# ---- Layer 3: Cross-field validation ----------------------------------------

def _validate_income_statement(stmt: IncomeStatement) -> IncomeStatement:
    """
    Layer 3: Run cross-field checks on extracted IS; penalize confidence for violations.
    Checks: COGS sanity, PAT=PBT-Tax, tax rate range, gross profit <= revenue.
    """
    adj = 0.0
    r   = stmt.revenue
    cogs = stmt.cogs
    pat  = stmt.pat
    pbt  = stmt.pbt
    tax  = stmt.tax_expense
    gp   = stmt.gross_profit

    # 1. COGS cannot exceed 2x revenue
    if r and cogs and abs(cogs) > 2.0 * abs(r):
        adj -= 0.10
        log.warning("[Val-IS] COGS (%.0f) > 2x Revenue (%.0f) — suspect value", cogs, r)

    # 2. PAT ≈ PBT - Tax (within 15% of PBT)
    if pat is not None and pbt is not None and tax is not None and abs(pbt) > 0:
        expected = pbt - tax
        if abs(pat - expected) / abs(pbt) > 0.15:
            adj -= 0.08
            log.warning("[Val-IS] PAT (%.0f) differs from PBT-Tax (%.0f) by >15%%", pat, expected)

    # 3. Tax rate between -10% and 60%
    if tax is not None and pbt is not None and abs(pbt) > 0:
        rate = tax / pbt
        if rate < -0.10 or rate > 0.60:
            adj -= 0.05
            log.warning("[Val-IS] Effective tax rate %.1f%% out of normal range", rate * 100)

    # 4. Gross profit cannot exceed revenue
    if gp is not None and r is not None and r > 0 and gp > r:
        adj -= 0.10
        log.warning("[Val-IS] Gross profit (%.0f) > Revenue (%.0f) — impossible", gp, r)

    if adj < 0:
        stmt.extraction_confidence = max(0.0, round(stmt.extraction_confidence + adj, 3))
    return stmt


def _validate_balance_sheet(stmt: BalanceSheet) -> BalanceSheet:
    """
    Layer 3: Run cross-field checks on extracted BS; penalize confidence for violations.
    Checks: BS equation balance, positive total assets.
    """
    adj = 0.0
    ta  = stmt.total_assets
    le  = stmt.total_liabilities_and_equity

    # 5. BS equation: Assets ≈ L + E (within 5%)
    if ta is not None and le is not None and abs(ta) > 0:
        diff_pct = abs(ta - le) / abs(ta)
        if diff_pct > 0.05:
            adj -= 0.10
            log.warning("[Val-BS] Assets (%.0f) vs L+E (%.0f): %.1f%% mismatch", ta, le, diff_pct * 100)

    # 6. Total assets must be positive
    if ta is not None and ta <= 0:
        adj -= 0.15
        log.warning("[Val-BS] Total assets non-positive: %.0f", ta)

    if adj < 0:
        stmt.extraction_confidence = max(0.0, round(stmt.extraction_confidence + adj, 3))
    return stmt


def _validate_cash_flow(stmt: CashFlowStatement) -> CashFlowStatement:
    """
    Layer 3: Run cross-field checks on extracted CF; penalize confidence for violations.
    Checks: CFO+CFI+CFF ≈ net change, capex sign auto-correction.
    """
    adj = 0.0

    # 7. CF reconciliation: CFO + CFI + CFF ≈ net change (within 10%)
    cfo = stmt.cash_from_operations
    cfi = stmt.cash_from_investing
    cff = stmt.cash_from_financing
    net = stmt.net_change_in_cash
    if cfo is not None and cfi is not None and cff is not None and net is not None and abs(net) > 0:
        computed = cfo + cfi + cff
        if abs(computed - net) / abs(net) > 0.10:
            adj -= 0.08
            log.warning("[Val-CF] CF reconciliation: sum=%.0f vs net_change=%.0f", computed, net)

    # 8. Capex sign auto-correction: capex must be negative (cash outflow)
    if stmt.capex is not None and stmt.capex > 0:
        log.info("[Val-CF] Capex %.0f is positive — auto-correcting to negative", stmt.capex)
        stmt.capex = -stmt.capex
        if cfo is not None:
            stmt.free_cash_flow = cfo + stmt.capex  # recalculate FCF

    if adj < 0:
        stmt.extraction_confidence = max(0.0, round(stmt.extraction_confidence + adj, 3))
    return stmt


# ---- Fix 1J: Unified validate-and-adjust entry point ------------------------

def _validate_and_adjust(stmt):
    """
    Fix 1J: Single dispatcher for all three statement validators.
    Dispatches to the correct Layer-3 validator based on type and returns
    the (possibly confidence-adjusted) statement.
    """
    if isinstance(stmt, IncomeStatement):
        return _validate_income_statement(stmt)
    elif isinstance(stmt, BalanceSheet):
        return _validate_balance_sheet(stmt)
    elif isinstance(stmt, CashFlowStatement):
        return _validate_cash_flow(stmt)
    return stmt


# ---- Fix 1H: Garbled text detection -----------------------------------------

def _detect_garbled_text(pdf, sample_pages: int = 10) -> bool:
    """
    Returns True if significant portion of the PDF has CID-encoded / garbled text.
    Checks first `sample_pages` pages for (cid:XX) artefacts. If >20% of sampled
    words contain CID codes, the document is considered garbled and local extraction
    confidence will be capped at 0.30 to force Claude API gap-fill.
    """
    total_words = 0
    garbled_words = 0
    cid_pattern = re.compile(r'\(cid:\d+\)')
    pages_to_check = list(pdf.pages[:sample_pages])
    for page in pages_to_check:
        try:
            words = page.extract_words() or []
            for w in words:
                total_words += 1
                if cid_pattern.search(w.get('text', '')):
                    garbled_words += 1
        except Exception:
            pass
    if total_words == 0:
        return False
    ratio = garbled_words / total_words
    if ratio > 0.20:
        log.warning(f"[LocalPDF] Garbled text detected: {garbled_words}/{total_words} words ({ratio:.1%}) are CID-encoded")
        return True
    return False


# ---- Year-column helper -----------------------------------------------------

def _year_cols_for_stmt(y1: int, y2: int, supplied: List[int]) -> List[Tuple[int, int]]:
    """
    Decide which (fiscal_year, col) pairs to extract.
    - If y1 != y2: use both columns filtered to supplied years.
    - If y1 == y2 (duplicate header): use col=1 with the latest supplied year.
    - Fallback: if nothing matched but we have rows, use col=1 with latest supplied.
    """
    pairs: List[Tuple[int, int]] = []
    if y1 and y2 and y1 != y2:
        for yr, col in [(y1, 1), (y2, 2)]:
            if not supplied or yr in supplied:
                pairs.append((yr, col))
    elif y1 and (not supplied or y1 in supplied):
        pairs.append((y1, 1))

    if not pairs and supplied and (y1 or y2):
        # Fallback: use latest supplied year with col 1
        pairs.append((supplied[-1], 1))

    return pairs


# ---- Public API -------------------------------------------------------------

def extract_local(
    path: str,
    company_name: str,
    fiscal_years: List[int],
    currency: str = "INR",
    unit: str = "Crores",
) -> FinancialData:
    """
    Extract all three financial statements from a PDF using local word-position parsing.
    No API key required. Returns a FinancialData object.
    """
    log.info(f"[LocalPDF] Opening {path}")
    income_statements: List[IncomeStatement] = []
    balance_sheets:    List[BalanceSheet]    = []
    cash_flows:        List[CashFlowStatement] = []

    # Some PDFs (e.g. large Tata Power FY2025, 600+ pages) use PDF 1.5 compressed
    # cross-reference streams that pdfminer (pdfplumber's engine) cannot parse.
    # Fallback: use pymupdf (fitz) to linearise/repair the PDF in-memory, then open
    # the repaired copy with pdfplumber.
    def _open_pdf(p: str):
        try:
            return pdfplumber.open(p)
        except Exception as primary_err:
            log.warning(f"[LocalPDF] pdfplumber.open failed ({primary_err}) — attempting pymupdf repair")
            try:
                import fitz  # pymupdf
                import tempfile, os
                doc = fitz.open(p)
                tmp = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False)
                tmp.close()
                doc.save(tmp.name, garbage=4, deflate=True, linear=True)
                doc.close()
                log.info(f"[LocalPDF] pymupdf repair successful — reopening with pdfplumber")
                return pdfplumber.open(tmp.name)
            except Exception as repair_err:
                log.error(f"[LocalPDF] pymupdf repair failed ({repair_err}) — extraction will be empty")
                raise primary_err

    with _open_pdf(path) as pdf:
        total = len(pdf.pages)
        log.info(f"[LocalPDF] {total} pages — scanning for financial statements…")

        # Fix 1H: detect garbled/CID-encoded text upfront
        is_garbled = _detect_garbled_text(pdf, sample_pages=10)

        page_map = scan_for_statement_pages(pdf, target_years=fiscal_years)
        log.info(f"[LocalPDF] Statement pages found: {page_map}")

        # ---- Income Statement
        if page_map.get("pl"):
            rows, from_unit, y1, y2 = extract_table_from_pages(pdf, page_map["pl"])
            log.info(f"[LocalPDF] P&L: {len(rows)} rows, unit={from_unit}, years={y1},{y2}")
            for yr, col in _year_cols_for_stmt(y1, y2, fiscal_years):
                stmt_rows = [{**r, "raw1": r["raw1"] if col == 1 else r["raw2"]} for r in rows]
                is_stmt = map_income_statement(stmt_rows, from_unit, unit, yr)
                income_statements.append(_validate_and_adjust(is_stmt))  # Layer 3 / Fix 1J

        # ---- Balance Sheet
        if page_map.get("bs"):
            rows, from_unit, y1, y2 = extract_table_from_pages(pdf, page_map["bs"])
            log.info(f"[LocalPDF] BS:  {len(rows)} rows, unit={from_unit}, years={y1},{y2}")
            for yr, col in _year_cols_for_stmt(y1, y2, fiscal_years):
                stmt_rows = [{**r, "raw1": r["raw1"] if col == 1 else r["raw2"]} for r in rows]
                bs_stmt = map_balance_sheet(stmt_rows, from_unit, unit, yr)
                balance_sheets.append(_validate_and_adjust(bs_stmt))  # Layer 3 / Fix 1J

        # ---- Cash Flow
        if page_map.get("cf"):
            rows, from_unit, y1, y2 = extract_table_from_pages(pdf, page_map["cf"])
            log.info(f"[LocalPDF] CF:  {len(rows)} rows, unit={from_unit}, years={y1},{y2}")
            for yr, col in _year_cols_for_stmt(y1, y2, fiscal_years):
                stmt_rows = [{**r, "raw1": r["raw1"] if col == 1 else r["raw2"]} for r in rows]
                cf_stmt = map_cash_flow(stmt_rows, from_unit, unit, yr)
                cash_flows.append(_validate_and_adjust(cf_stmt))  # Layer 3 / Fix 1J

    all_years = sorted(set(
        [s.fiscal_year for s in income_statements] +
        [s.fiscal_year for s in balance_sheets] +
        [s.fiscal_year for s in cash_flows]
    ))

    all_stmts = income_statements + balance_sheets + cash_flows
    avg_conf = (sum(s.extraction_confidence for s in all_stmts) / len(all_stmts)
                if all_stmts else 0.5)

    # Fix 1H: cap confidence for garbled PDFs to force Claude API gap-fill
    if is_garbled:
        avg_conf = min(avg_conf, 0.30)
        log.warning("[LocalPDF] CID-garbled PDF — confidence capped at 0.30 to force API gap-fill.")

    # If P&L pages were found but revenue is still None, lower confidence
    # so extractor.py triggers the Claude API gap-fill pass.
    has_revenue = any(s.revenue is not None and s.revenue > 0 for s in income_statements)
    if page_map.get("pl") and not has_revenue:
        log.warning("[LocalPDF] P&L pages found but no revenue mapped — lowering confidence to trigger API gap-fill.")
        avg_conf = min(avg_conf, 0.50)

    return FinancialData(
        company_name=company_name,
        currency=currency,
        unit=unit,
        fiscal_years=all_years or fiscal_years,
        income_statements=income_statements,
        balance_sheets=balance_sheets,
        cash_flow_statements=cash_flows,
        metadata=ExtractionMetadata(
            source_type="pdf_local",
            model_used="pdfplumber/local",
            overall_confidence=round(avg_conf, 3),
        ),
    )
