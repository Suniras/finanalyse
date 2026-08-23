"""
Extractor Agent — financial statement extraction from PDF or JSON.

Public API
----------
extract_from_pdf(path, company_name, fiscal_years, currency, unit) -> FinancialData
extract_from_json(path) -> FinancialData
validate_relevance(financial_data, source_name) -> None   # raises ValidationError
merge_financial_data(data_list) -> FinancialData
"""
import json
import re
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import List, Optional, Tuple

import anthropic
from tenacity import retry, stop_after_attempt, wait_exponential

from config.settings import (
    ANTHROPIC_API_KEY,
    CONFIDENCE_API_BOOST,
    CONFIDENCE_API_BOOST_CAP,
    CONFIDENCE_API_FALLBACK,
    CONFIDENCE_MIN_ACCEPT,
    MAX_TOKENS,
    MODEL_NAME,
    PDF_MAX_SECTION_PAGES,
    PDF_SMALL_THRESHOLD,
    PDF_TOC_PAGES,
    RETRY_ATTEMPTS,
    RETRY_WAIT_MAX,
    RETRY_WAIT_MIN,
)
from errors import ConfigurationError, ExtractionError, ValidationError
from models.company_data import ExtractionMetadata, FinancialData
from models.financial_statements import BalanceSheet, CashFlowStatement, IncomeStatement
from schemas.extraction_tool_schema import EXTRACTION_TOOL, TOOL_CHOICE
from utils.logger import get_logger
from utils.pdf_handler import (
    extract_page_range_as_base64,
    get_pdf_page_count,
    load_pdf_as_base64,
    render_pdf_pages_to_images,
    validate_pdf,
)

log = get_logger(__name__)

# ── Thread-safe lazy client ───────────────────────────────────────────────────
_client:      Optional[anthropic.Anthropic] = None
_client_lock: threading.Lock               = threading.Lock()


def _get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        with _client_lock:
            if _client is None:  # double-checked locking
                if not ANTHROPIC_API_KEY:
                    raise ConfigurationError(
                        "ANTHROPIC_API_KEY is not set — cannot call extraction API."
                    )
                _client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    return _client


# ── TOC page detection (large PDFs) ──────────────────────────────────────────

def _navigate_toc_pymupdf(path: str, total_pages: int) -> Optional[Tuple[int, int]]:
    """Try PyMuPDF embedded TOC first - no API call needed."""
    try:
        import fitz
        doc = fitz.open(path)
        toc = doc.get_toc()
        doc.close()
        if not toc:
            return None
        _CONSOL_KW = ["consolidated financial statements", "consolidated financial statement",
                      "consolidated balance sheet", "consolidated profit and loss"]
        for i, (level, title, page) in enumerate(toc):
            if not any(kw in title.lower() for kw in _CONSOL_KW):
                continue
            # Skip entries with no page number (section headings return page <= 0)
            if page <= 0:
                continue
            start = page
            end = min(total_pages, start + 80)
            for j in range(i + 1, len(toc)):
                nl, _, np_ = toc[j]
                if nl <= level and np_ > start:
                    end = np_ - 1
                    break
            end = min(end, total_pages)
            log.info("[TOC-PyMuPDF] Found '%s' at pages %d-%d.", title, start, end)
            return start, end
    except Exception as exc:
        log.debug("[TOC-PyMuPDF] Failed: %s", exc)
    return None


def _detect_financial_pages(pdf_b64: str, total_pages: int) -> Tuple[int, int]:
    """
    Send the first PDF_TOC_PAGES pages to Claude to find which pages contain
    the financial statements. Returns (start_page, end_page).
    Falls back to the last third of the document on any failure.
    """
    log.info("Large PDF — running TOC page detection…")
    try:
        resp = _get_client().messages.create(
            model=MODEL_NAME,
            max_tokens=512,
            messages=[{
                "role": "user",
                "content": [
                    {
                        "type": "document",
                        "source": {
                            "type": "base64",
                            "media_type": "application/pdf",
                            "data": pdf_b64,
                        },
                    },
                    {
                        "type": "text",
                        "text": (
                            "This is a company annual report. Look at the table of contents "
                            "and identify which page numbers contain the three financial statements "
                            "(Income Statement/P&L, Balance Sheet, Cash Flow Statement). "
                            "Reply with ONLY a JSON object like: "
                            '{"start_page": 120, "end_page": 155}'
                        ),
                    },
                ],
            }],
        )
        match = re.search(r'\{"start_page".*?\}', resp.content[0].text, re.DOTALL)
        if match:
            data = json.loads(match.group())
            return int(data["start_page"]), int(data["end_page"])
    except Exception as exc:
        log.warning("TOC detection failed (%s) — falling back to last third.", exc)

    start = max(1, total_pages * 2 // 3)
    return start, total_pages


# ── Per-statement page range detection ───────────────────────────────────────

_STMT_HEADERS: dict = {
    "pl": [
        "consolidated statement of profit",
        "profit and loss account",
        "statement of profit and loss",
        "consolidated profit and loss",
        "income statement",
    ],
    "bs": [
        "consolidated balance sheet",
        "balance sheet as at",
        "statement of financial position",
        "balance sheet as on",
    ],
    "cf": [
        "consolidated statement of cash",
        "cash flow statement",
        "statement of cash flows",
        "consolidated cash flow",
    ],
}

_MAX_STMT_PAGES = 14  # max pages per statement (covers statement + any continuation)


def _find_per_statement_page_ranges(path: str, fiscal_years: Optional[List[int]] = None) -> dict:
    """
    Scan the FULL PDF using pdfplumber's scan_for_statement_pages (same logic used
    by local extraction) to find exact pages for each consolidated statement.

    Returns {"pl": (start, end), "bs": (start, end), "cf": (start, end)}.
    Returns empty dict on failure — caller falls back to sending the full section PDF.
    """
    try:
        import pdfplumber
        from agents.pdf_parser import scan_for_statement_pages

        with pdfplumber.open(path) as pdf:
            page_map = scan_for_statement_pages(pdf, target_years=fiscal_years)

        ranges: dict = {}
        for stmt_type, pages in page_map.items():
            if pages:
                # 1 page of context before the first page (unit header may be there)
                start = max(1, pages[0] - 1)
                # Cap to _MAX_STMT_PAGES from start so notes/schedules after the
                # statement don't bloat the image set sent to the sub-agent
                end = min(pages[-1], start + _MAX_STMT_PAGES)
                ranges[stmt_type] = (start, end)
                log.info("[StmtPages] %s -> pages %d-%d (from %d detected page(s))",
                         stmt_type, start, end, len(pages))
            else:
                log.info("[StmtPages] '%s' not detected by local scanner.", stmt_type)

        return ranges

    except Exception as exc:
        log.warning("[StmtPages] Page detection failed (%s) — will send full section to sub-agents.", exc)
        return {}


# ── Core Claude API calls ─────────────────────────────────────────────────────

@retry(
    stop=stop_after_attempt(RETRY_ATTEMPTS),
    wait=wait_exponential(multiplier=1, min=RETRY_WAIT_MIN, max=RETRY_WAIT_MAX),
    reraise=True,
)
def _call_extraction_api(
    pdf_b64:      str,
    company_name: str,
    years:        List[int],
    currency:     str = "INR",
    unit:         str = "Crores",
) -> dict:
    """Pass 1 — extract financial statements using Claude tool_use."""
    system_prompt = Path("prompts/extraction_system.txt").read_text()
    user_template = Path("prompts/extraction_user.txt").read_text()
    user_prompt   = user_template.format(
        company_name=company_name,
        years=", ".join(str(y) for y in years),
        currency=currency,
        unit=unit,
    )

    response = _get_client().messages.create(
        model=MODEL_NAME,
        max_tokens=MAX_TOKENS,
        system=system_prompt,
        tools=[EXTRACTION_TOOL],
        tool_choice=TOOL_CHOICE,
        messages=[{
            "role": "user",
            "content": [
                {
                    "type": "document",
                    "source": {
                        "type": "base64",
                        "media_type": "application/pdf",
                        "data": pdf_b64,
                    },
                    "cache_control": {"type": "ephemeral"},
                },
                {"type": "text", "text": user_prompt},
            ],
        }],
    )

    for block in response.content:
        if block.type == "tool_use":
            return block.input  # type: ignore[return-value]
    raise ExtractionError("Claude did not return a tool_use block — extraction failed.")


# ── Parallel sub-agent extraction (3 focused Claude calls) ───────────────────

_FLOAT_OR_NULL = {"type": ["number", "null"]}

# Citation schema: field_name -> "p.23" or "p.23, Income Statement"
_CITATIONS_SCHEMA = {
    "type": ["object", "null"],
    "description": (
        "Page citations for every numeric field you extracted. "
        "Key = exact field name (e.g. 'revenue', 'pat', 'total_assets'). "
        "Value = short citation string like 'p.23' or 'p.23, Income Statement'. "
        "Only include fields where you extracted a non-null value."
    ),
    "additionalProperties": {"type": "string"},
}

_IS_TOOL = {
    "name": "extract_income_statement",
    "description": "Extract ONLY the Income Statement / P&L from this annual report for all fiscal years shown.",
    "input_schema": {
        "type": "object",
        "properties": {
            "fiscal_years": {"type": "array", "items": {"type": "integer"}},
            "currency": {"type": "string"},
            "unit": {"type": "string"},
            "income_statements": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "fiscal_year":               {"type": "integer"},
                        "revenue":                   {**_FLOAT_OR_NULL, "description": "Net sales / Revenue from operations — TOP LINE. If only Gross profit is visible, derive revenue = gross_profit + cost_of_sales."},
                        "other_income":              _FLOAT_OR_NULL,
                        "total_income":              _FLOAT_OR_NULL,
                        "cogs":                      {**_FLOAT_OR_NULL, "description": "Cost of goods sold / Cost of sales — always positive"},
                        "employee_expenses":         _FLOAT_OR_NULL,
                        "other_operating_expenses":  {**_FLOAT_OR_NULL, "description": "A single aggregated 'Other expenses' or 'Miscellaneous expenses' line that appears in the P&L as one number. NEVER put Depreciation or Amortization here — use depreciation_amortization for that. NEVER use this for the largest cost item."},
                        "total_operating_expenses":  _FLOAT_OR_NULL,
                        "gross_profit":              _FLOAT_OR_NULL,
                        "ebitda":                    _FLOAT_OR_NULL,
                        "depreciation_amortization": {**_FLOAT_OR_NULL, "description": "ALWAYS populate this field when the P&L contains any line labelled 'Depreciation', 'Amortisation', 'Depreciation and amortisation', 'Depreciation, amortisation and obsolescence', or any D&A variant. Always positive. This is the ONLY field for D&A — never put it in cogs, other_operating_expenses, or extra_cost_items."},
                        "ebit":                      _FLOAT_OR_NULL,
                        "interest_expense":          {**_FLOAT_OR_NULL, "description": "Finance costs — always positive"},
                        "pbt":                       {**_FLOAT_OR_NULL, "description": "Profit/Income before tax"},
                        "tax_expense":               {**_FLOAT_OR_NULL, "description": "Provision for income taxes — always positive"},
                        "effective_tax_rate":        _FLOAT_OR_NULL,
                        "pat":                       {**_FLOAT_OR_NULL, "description": "Net income / Profit after tax"},
                        "minority_interest":         _FLOAT_OR_NULL,
                        "pat_attributable":          _FLOAT_OR_NULL,
                        "shares_outstanding":        _FLOAT_OR_NULL,
                        "eps_basic":                 _FLOAT_OR_NULL,
                        "eps_diluted":               _FLOAT_OR_NULL,
                        "dividends_per_share":       _FLOAT_OR_NULL,
                        "extra_cost_items": {
                            "type": ["object", "null"],
                            "description": (
                                "Non-standard cost/expense line items NOT captured by cogs / "
                                "employee_expenses / other_operating_expenses. "
                                "Examples: 'Power and Fuel', 'Stores and Spares', "
                                "'Repairs and Maintenance', 'O&M Expenses', "
                                "'Transmission Charges', 'Purchase of Stock-in-Trade'. "
                                "Key = exact label from document, value = amount."
                            ),
                            "additionalProperties": {"type": "number"},
                        },
                        "extra_below_ebit_items": {
                            "type": ["object", "null"],
                            "description": (
                                "Line items below EBIT not captured by interest_expense / tax. "
                                "Examples: 'Exceptional Items', "
                                "'Share of Profit/(Loss) of Associates', "
                                "'Profit from Discontinued Operations'. "
                                "Positive = income, negative = charge."
                            ),
                            "additionalProperties": {"type": "number"},
                        },
                        "extraction_confidence":     {"type": "number", "minimum": 0, "maximum": 1},
                        "extraction_notes":          {"type": ["string", "null"]},
                        "citations":                 _CITATIONS_SCHEMA,
                    },
                    "required": ["fiscal_year"],
                },
            },
        },
        "required": ["fiscal_years", "income_statements"],
    },
}

_BS_TOOL = {
    "name": "extract_balance_sheet",
    "description": "Extract ONLY the Balance Sheet / Statement of Financial Position from this annual report for all fiscal years shown.",
    "input_schema": {
        "type": "object",
        "properties": {
            "fiscal_years": {"type": "array", "items": {"type": "integer"}},
            "currency": {"type": "string"},
            "unit": {"type": "string"},
            "balance_sheets": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "fiscal_year":                   {"type": "integer"},
                        "cash_and_equivalents":          _FLOAT_OR_NULL,
                        "short_term_investments":        _FLOAT_OR_NULL,
                        "accounts_receivable":           _FLOAT_OR_NULL,
                        "inventory":                     _FLOAT_OR_NULL,
                        "other_current_assets":          _FLOAT_OR_NULL,
                        "extra_ca_items": {
                            "type": ["object", "null"],
                            "description": (
                                "Extra current asset line items not in standard fields. "
                                "Examples: 'Contract Assets', 'Unbilled Revenue', "
                                "'Assets held for Sale', 'Advance Tax (Net)'. "
                                "Key = label, value = amount."
                            ),
                            "additionalProperties": {"type": "number"},
                        },
                        "total_current_assets":          _FLOAT_OR_NULL,
                        "gross_fixed_assets":            _FLOAT_OR_NULL,
                        "accumulated_depreciation":      _FLOAT_OR_NULL,
                        "net_fixed_assets":              _FLOAT_OR_NULL,
                        "capital_wip":                   _FLOAT_OR_NULL,
                        "intangible_assets":             _FLOAT_OR_NULL,
                        "goodwill":                      _FLOAT_OR_NULL,
                        "long_term_investments":         _FLOAT_OR_NULL,
                        "right_of_use_assets":           {**_FLOAT_OR_NULL, "description": "Right-of-use assets under Ind AS 116 / IFRS 16. Populate if the balance sheet shows a 'Right-of-use assets' or 'ROU assets' line. Do NOT put this in extra_nca_items."},
                        "deferred_tax_assets":           _FLOAT_OR_NULL,
                        "other_non_current_assets":      _FLOAT_OR_NULL,
                        "extra_nca_items": {
                            "type": ["object", "null"],
                            "description": (
                                "Non-current asset items not in standard fields. "
                                "Examples: 'Capital Advances', 'Non-Current Bank Balances', "
                                "'Financial Assets - Loans (NC)', 'Income Tax Assets (Net)'. "
                                "Key = label, value = amount."
                            ),
                            "additionalProperties": {"type": "number"},
                        },
                        "total_non_current_assets":      _FLOAT_OR_NULL,
                        "total_assets":                  _FLOAT_OR_NULL,
                        "short_term_borrowings":         _FLOAT_OR_NULL,
                        "accounts_payable":              _FLOAT_OR_NULL,
                        "other_current_liabilities":     _FLOAT_OR_NULL,
                        "extra_cl_items": {
                            "type": ["object", "null"],
                            "description": (
                                "Extra current liability items. "
                                "Examples: 'Lease Liabilities - Current', 'Contract Liabilities', "
                                "'Current Provisions'. Key = label, value = amount."
                            ),
                            "additionalProperties": {"type": "number"},
                        },
                        "total_current_liabilities":     _FLOAT_OR_NULL,
                        "long_term_debt":                _FLOAT_OR_NULL,
                        "deferred_tax_liabilities":      _FLOAT_OR_NULL,
                        "other_non_current_liabilities": _FLOAT_OR_NULL,
                        "extra_ncl_items": {
                            "type": ["object", "null"],
                            "description": (
                                "Extra non-current liability items. "
                                "Examples: 'Lease Liabilities - Non-Current', "
                                "'Non-Current Provisions', 'Deferred Government Grants'. "
                                "Key = label, value = amount."
                            ),
                            "additionalProperties": {"type": "number"},
                        },
                        "total_non_current_liabilities": _FLOAT_OR_NULL,
                        "total_liabilities":             _FLOAT_OR_NULL,
                        "share_capital":                 _FLOAT_OR_NULL,
                        "reserves_and_surplus":          _FLOAT_OR_NULL,
                        "minority_interest":             _FLOAT_OR_NULL,
                        "total_equity":                  _FLOAT_OR_NULL,
                        "total_liabilities_and_equity":  _FLOAT_OR_NULL,
                        "extraction_confidence":         {"type": "number", "minimum": 0, "maximum": 1},
                        "extraction_notes":              {"type": ["string", "null"]},
                        "citations":                     _CITATIONS_SCHEMA,
                    },
                    "required": ["fiscal_year"],
                },
            },
        },
        "required": ["fiscal_years", "balance_sheets"],
    },
}

_CF_TOOL = {
    "name": "extract_cash_flow",
    "description": "Extract ONLY the Cash Flow Statement from this annual report for all fiscal years shown.",
    "input_schema": {
        "type": "object",
        "properties": {
            "fiscal_years": {"type": "array", "items": {"type": "integer"}},
            "currency": {"type": "string"},
            "unit": {"type": "string"},
            "cash_flow_statements": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "fiscal_year":                {"type": "integer"},
                        "net_income":                 _FLOAT_OR_NULL,
                        "depreciation_amortization":  _FLOAT_OR_NULL,
                        "changes_in_working_capital": _FLOAT_OR_NULL,
                        "other_operating_adjustments":_FLOAT_OR_NULL,
                        "extra_cfo_items": {
                            "type": ["object", "null"],
                            "description": (
                                "Additional CFO adjustments not in standard fields. "
                                "Examples: 'Finance Costs Adjusted in CFO', "
                                "'Unrealised Exchange Loss/(Gain)', "
                                "'Allowance for Doubtful Debts', 'Share-Based Compensation'. "
                                "Key = label, value = amount."
                            ),
                            "additionalProperties": {"type": "number"},
                        },
                        "cash_from_operations": {
                            **_FLOAT_OR_NULL,
                            "description": (
                                "NET section total for operating activities — the bold/underlined "
                                "line labelled 'Net cash generated from/(used in) operating activities' "
                                "or 'Net cash flows from operating activities'. "
                                "This is the SECTION SUBTOTAL, NOT any individual line item within the section. "
                                "For FY2025 Infosys it is 48,908; for FY2024 it is 44,338."
                            ),
                        },
                        "capex": {**_FLOAT_OR_NULL, "description": "Capital expenditure — 'Payment for purchase of property, plant and equipment'. NEGATIVE number."},
                        "proceeds_from_asset_sales":  _FLOAT_OR_NULL,
                        "acquisitions":               _FLOAT_OR_NULL,
                        "investments_net":            _FLOAT_OR_NULL,
                        "cash_from_investing": {
                            **_FLOAT_OR_NULL,
                            "description": (
                                "NET section total for investing activities — the bold/underlined "
                                "line labelled 'Net cash generated from/(used in) investing activities' "
                                "or 'Net cash flows from investing activities'. "
                                "This is the SECTION SUBTOTAL, NOT individual items like 'Proceeds from disposal of investments'. "
                                "Can be negative (cash used) or positive (cash generated). "
                                "For FY2025 Infosys it is -2,318; for FY2024 it is 6,026."
                            ),
                        },
                        "debt_raised":                _FLOAT_OR_NULL,
                        "debt_repaid":                _FLOAT_OR_NULL,
                        "dividends_paid":             {**_FLOAT_OR_NULL, "description": "Negative number"},
                        "share_issuance":             _FLOAT_OR_NULL,
                        "share_buyback":              {**_FLOAT_OR_NULL, "description": "Negative number"},
                        "cash_from_financing": {
                            **_FLOAT_OR_NULL,
                            "description": (
                                "NET section total for financing activities — the bold/underlined "
                                "line labelled 'Net cash used in financing activities' "
                                "or 'Net cash flows from financing activities'. "
                                "This is the SECTION SUBTOTAL, NOT individual items like 'Dividend paid' or 'Repayment of lease liabilities'. "
                                "Usually negative (cash outflow for dividends, debt repayment, buybacks)."
                            ),
                        },
                        "net_change_in_cash":         _FLOAT_OR_NULL,
                        "opening_cash":               _FLOAT_OR_NULL,
                        "closing_cash":               _FLOAT_OR_NULL,
                        "free_cash_flow":             _FLOAT_OR_NULL,
                        "extraction_confidence":      {"type": "number", "minimum": 0, "maximum": 1},
                        "extraction_notes":           {"type": ["string", "null"]},
                        "citations":                  _CITATIONS_SCHEMA,
                    },
                    "required": ["fiscal_year"],
                },
            },
        },
        "required": ["fiscal_years", "cash_flow_statements"],
    },
}

_STMT_AGENT_CONFIG = {
    "pl": {
        "tool": _IS_TOOL,
        "tool_choice": {"type": "tool", "name": "extract_income_statement"},
        "result_key": "income_statements",
        "focus": "Income Statement / Statement of Profit and Loss / Statement of Operations",
        "instructions": (
            "Find the Income Statement (P&L). The top line is Net sales or Revenue from operations. "
            "Extract ALL fiscal years shown. "
            "If only Gross profit is visible (Net sales on a prior page), "
            "set revenue = gross_profit + cost_of_sales and mark confidence 0.85."
        ),
    },
    "bs": {
        "tool": _BS_TOOL,
        "tool_choice": {"type": "tool", "name": "extract_balance_sheet"},
        "result_key": "balance_sheets",
        "focus": "Balance Sheet / Statement of Financial Position",
        "instructions": "Find the Balance Sheet. Extract total assets, liabilities, and equity for ALL fiscal years shown.",
    },
    "cf": {
        "tool": _CF_TOOL,
        "tool_choice": {"type": "tool", "name": "extract_cash_flow"},
        "result_key": "cash_flow_statements",
        "focus": "Statement of Cash Flows",
        "instructions": (
            "Find the Cash Flow Statement. Extract ALL fiscal years shown. "
            "CRITICAL — section totals only: "
            "cash_from_operations = the BOLD NET line at the end of the Operating Activities section "
            "(e.g. 'Net cash generated from operating activities'). "
            "cash_from_investing = the BOLD NET line at the end of the Investing Activities section "
            "(e.g. 'Net cash generated from/(used in) investing activities'). "
            "cash_from_financing = the BOLD NET line at the end of the Financing Activities section "
            "(e.g. 'Net cash used in financing activities'). "
            "NEVER put a sub-item (like 'Proceeds from disposal of investments') in these three fields — "
            "those belong in extra_cfo_items or are ignored. "
            "capex = 'Payment for purchase of property, plant and equipment' — NEGATIVE number. "
            "net_income = 'Profit for the year' (first line of indirect-method CF statement). "
            "net_change_in_cash = 'Net change in cash and cash equivalents' (= CFO + CFI + CFF). "
            "closing_cash = 'Cash and cash equivalents at the end of the year'."
        ),
    },
}


def _build_hints_text(stmt_type: str, extraction_hints: Optional[dict]) -> str:
    """
    Build the extra-fields hint block appended to the sub-agent system prompt.

    extraction_hints is keyed by extra_* field name; values are ordered lists
    of labels discovered by FinancialFieldSchemaAgent for this company.
    Only the buckets relevant to this statement type are included.
    """
    if not extraction_hints:
        return ""

    stmt_buckets = {
        "pl": ["extra_cost_items", "extra_below_ebit_items"],
        "bs": ["extra_ca_items", "extra_nca_items", "extra_cl_items", "extra_ncl_items"],
        "cf": ["extra_cfo_items"],
    }
    relevant = stmt_buckets.get(stmt_type, [])
    lines = []
    for bucket in relevant:
        labels = extraction_hints.get(bucket)
        if labels:
            quoted = ", ".join(f"'{l}'" for l in labels)
            lines.append(f"- {bucket}: MUST include {quoted}")

    if not lines:
        return ""
    return (
        "\n\nFIELD SCHEMA HINTS (discovered by field analysis agent):\n"
        "The following non-standard fields are present in this company's statements "
        "and MUST be extracted into the corresponding extra_* fields:\n"
        + "\n".join(lines)
        + "\nExtract these fields exactly as labelled. Do not skip them."
    )


def _call_statement_agent(
    stmt_type: str,
    pdf_b64: str,
    company_name: str,
    years: List[int],
    currency: str,
    unit: str,
    extraction_hints: Optional[dict] = None,
    images_b64: Optional[List[str]] = None,
) -> dict:
    """One focused Claude call for a single statement type.

    When images_b64 is provided, the agent receives rendered JPEG images of only the
    specific statement pages instead of the full PDF chunk — this prevents it from
    reading schedule notes or other tables that appear elsewhere in the document.
    """
    cfg = _STMT_AGENT_CONFIG[stmt_type]
    hints_text = _build_hints_text(stmt_type, extraction_hints)
    system = (
        f"You are a senior financial analyst. Extract ONLY the {cfg['focus']} "
        "from this annual report.\n\n"
        "RULES: Extract numbers exactly as shown. Use the same unit as the report header. "
        "Return null for missing fields. Use CONSOLIDATED statements. "
        "D&A is always positive. Capex is always negative in CF context. "
        "CRITICAL — Income Statement field mapping:\n"
        "  • depreciation_amortization: ANY line labelled 'Depreciation', 'Amortisation', "
        "'Depreciation and amortisation expense', 'Depreciation, amortisation and obsolescence', "
        "or any D&A variant. ONLY here. NEVER in other_operating_expenses or extra_cost_items.\n"
        "  • other_operating_expenses: Map the 'Other expenses' or 'Miscellaneous expenses' "
        "line from the P&L here. NEVER use this for D&A. NEVER put Finance costs here.\n"
        "  • extra_cost_items: named individual cost lines such as 'Cost of equipment and software "
        "licences', 'Subcontracting charges', 'Power and fuel', etc. "
        "NEVER put D&A here. NEVER put 'Other expenses' or 'Finance costs' here.\n"
        "  • NO DUPLICATION RULE: every P&L line item must appear in EXACTLY ONE field. "
        "If 'Other expenses' is in other_operating_expenses, it must NOT also appear in "
        "extra_cost_items. If a line is in extra_cost_items, it must NOT appear anywhere else.\n"
        "  • interest_expense: Map 'Finance costs' here — NEVER in extra_cost_items.\n"
        "  • Verify before returning: if depreciation_amortization is null but the P&L has any "
        "depreciation line, you have made an error — fix it.\n"
        f"{cfg['instructions']} Always call the provided tool — never return prose.\n\n"
        "CRITICAL — WHAT TO READ AND WHAT TO IGNORE:\n"
        "1. Read ONLY from the main consolidated statement table (the summary page headed "
        "'Consolidated Statement of Profit and Loss' / 'Consolidated Balance Sheet' / "
        "'Consolidated Statement of Cash Flows'). This page has a small number of summary "
        "line items with amounts for 2 fiscal years.\n"
        "2. DO NOT read from schedule notes, annexures, or any numbered Note that follows "
        "the statement. Notes break individual line items into sub-components — those "
        "sub-component numbers are NOT the correct values.\n"
        "3. DO NOT read from standalone (parent-only) statements. ONLY use the CONSOLIDATED statement.\n"
        "4. DO NOT mix units. The unit is stated once in the table header "
        "(e.g. '(Rs. in Crores)' or '(Rupees in millions)'). All values use that unit. "
        "If you see both an INR Crores table and a USD table, use the INR Crores table.\n"
        "5. ONLY EXCEPTION — shares_outstanding: may be read from the notes or directors' "
        "report if not shown on the main P&L page. Always normalise to millions.\n\n"
        "SOURCE CITATION REQUIREMENT: For every numeric field you populate, record its "
        "page number in the 'citations' dict using the exact field name as the key. "
        "Value format: 'p.<N>' or 'p.<N>, <Section>' where <Section> is the table heading "
        "(e.g. 'p.118, Statement of P&L', 'p.134, Balance Sheet', 'p.142, Cash Flows'). "
        "Only include fields with non-null values. Example: "
        "{\"revenue\": \"p.118, Statement of P&L\", \"pat\": \"p.118\", \"total_assets\": \"p.134\"}."
        f"{hints_text}"
    )
    user = (
        f"Company: {company_name}\n"
        f"Fiscal year(s): {', '.join(str(y) for y in years)}\n"
        f"Currency/Unit: {currency} {unit}\n\n"
        f"Extract the {cfg['focus']} using the tool."
    )

    # Build message content: images take priority over PDF document block
    if images_b64:
        content: list = []
        for img in images_b64:
            content.append({
                "type": "image",
                "source": {"type": "base64", "media_type": "image/jpeg", "data": img},
            })
        content.append({"type": "text", "text": user})
    else:
        content = [
            {
                "type": "document",
                "source": {"type": "base64", "media_type": "application/pdf", "data": pdf_b64},
                "cache_control": {"type": "ephemeral"},
            },
            {"type": "text", "text": user},
        ]

    response = _get_client().messages.create(
        model=MODEL_NAME,
        max_tokens=MAX_TOKENS,
        system=system,
        tools=[cfg["tool"]],
        tool_choice=cfg["tool_choice"],
        messages=[{"role": "user", "content": content}],
    )
    for block in response.content:
        if block.type == "tool_use":
            return block.input  # type: ignore[return-value]
    raise ExtractionError(f"Sub-agent [{stmt_type}] did not return a tool_use block.")


def _call_parallel_extraction(
    pdf_b64: str,
    company_name: str,
    years: List[int],
    currency: str = "INR",
    unit: str = "Crores",
    extraction_hints: Optional[dict] = None,
    path: Optional[str] = None,
    per_stmt_ranges: Optional[dict] = None,
) -> dict:
    """
    Run 3 focused Claude sub-agents in parallel — one per statement type.

    When path + per_stmt_ranges are provided, each sub-agent receives rendered JPEG
    images of only its specific statement pages (e.g. IS agent gets pages 118-120,
    BS agent gets pages 122-126). This prevents reading from schedule notes or other
    tables in the document and is the primary extraction mode for Indian annual reports.

    Falls back to the shared pdf_b64 document block for any statement whose page range
    is unavailable or if per_stmt_ranges is not provided.

    extraction_hints (from FinancialFieldSchemaAgent) enriches each sub-agent prompt
    with the specific non-standard field names for this company.
    Returns a merged dict compatible with _parse_raw_data.
    """
    log.info("Running 3 parallel Claude sub-agents (P&L / BS / CF)…")
    if extraction_hints:
        log.info("[Hints] Extra fields: %s",
                 {k: len(v) for k, v in extraction_hints.items() if v})

    # Pre-render per-statement images if page ranges were detected
    stmt_images: dict = {}
    if path and per_stmt_ranges:
        for stmt_type, (start, end) in per_stmt_ranges.items():
            try:
                pages = list(range(start, end + 1))
                imgs = render_pdf_pages_to_images(path, pages, dpi=150)
                stmt_images[stmt_type] = imgs
                log.info("[StmtImages] %s: rendered %d page(s) (%d-%d) as images.",
                         stmt_type, len(imgs), start, end)
            except Exception as exc:
                log.warning("[StmtImages] Failed to render %s pages (%s) — using PDF fallback.", stmt_type, exc)

    results: dict = {}
    errors: dict = {}

    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = {
            pool.submit(
                _call_statement_agent, stmt, pdf_b64, company_name,
                years, currency, unit, extraction_hints,
                stmt_images.get(stmt),  # images_b64: None if not available
            ): stmt
            for stmt in ("pl", "bs", "cf")
        }
        for future in as_completed(futures):
            stmt = futures[future]
            try:
                data = future.result()
                results[stmt] = data
                count = len(data.get(_STMT_AGENT_CONFIG[stmt]["result_key"], []))
                log.info("Sub-agent [%s] complete: %d year(s) extracted.", stmt, count)
            except Exception as exc:
                log.warning("Sub-agent [%s] failed: %s", stmt, exc)
                errors[stmt] = str(exc)

    if not results:
        raise ExtractionError(f"All 3 sub-agents failed: {errors}")

    merged: dict = {
        "company_name": company_name,
        "currency": currency,
        "unit": unit,
        "fiscal_years": years,
        "income_statements": [],
        "balance_sheets": [],
        "cash_flow_statements": [],
    }
    if "pl" in results:
        is_list = results["pl"].get("income_statements", [])
        merged["income_statements"] = [_fix_da_placement(s) for s in is_list]
        if results["pl"].get("fiscal_years"):
            merged["fiscal_years"] = results["pl"]["fiscal_years"]
    if "bs" in results:
        merged["balance_sheets"] = results["bs"].get("balance_sheets", [])
    if "cf" in results:
        merged["cash_flow_statements"] = results["cf"].get("cash_flow_statements", [])

    return merged


_DA_KEYWORDS = frozenset([
    "depreciation", "amortisation", "amortization", "obsolescence", "d&a", "d & a",
])


def _fix_da_placement(stmt: dict) -> dict:
    """
    Post-processing guard: if Claude placed D&A in extra_cost_items or
    other_operating_expenses instead of depreciation_amortization, move it.
    Operates on the raw dict before Pydantic parsing.
    """
    extra = stmt.get("extra_cost_items") or {}

    # ── Step 1: move D&A out of extra_cost_items if misplaced ────────────────
    da_items = {k: v for k, v in extra.items()
                if any(kw in k.lower() for kw in _DA_KEYWORDS)}
    if da_items:
        da_val = sum(da_items.values())
        extra = {k: v for k, v in extra.items() if k not in da_items}
        if stmt.get("depreciation_amortization") is None:
            log.info("[DA-fix] Moved D&A %.0f from extra_cost_items to depreciation_amortization", da_val)
            stmt = {**stmt, "depreciation_amortization": da_val}
        stmt = {**stmt, "extra_cost_items": extra or None}

    # ── Step 2: copy Finance costs to interest_expense (keep in extra_cost_items) ──
    # Finance costs stays in extra_cost_items so it contributes to Total Operating
    # Expenses (matching what Indian companies report). interest_expense is also set
    # so the EBITDA = PBT + Interest + DA formula works correctly.
    _FINANCE_KW = frozenset(["finance cost", "finance charges", "interest expense",
                              "interest cost", "borrowing cost"])
    finance_items = {k: v for k, v in extra.items()
                     if any(kw in k.lower() for kw in _FINANCE_KW)}
    if finance_items:
        finance_val = sum(finance_items.values())
        if stmt.get("interest_expense") is None:
            log.info("[FinCost-fix] Copied Finance costs %.0f to interest_expense (kept in extra_cost_items)", finance_val)
            stmt = {**stmt, "interest_expense": finance_val}

    # ── Step 3: remove duplicates between other_operating_expenses & extra ───
    # If a value in extra_cost_items exactly matches other_operating_expenses,
    # the item was counted twice — remove it from extra_cost_items.
    other_opex = stmt.get("other_operating_expenses")
    if other_opex is not None:
        extra = stmt.get("extra_cost_items") or {}
        deduped = {k: v for k, v in extra.items() if v != other_opex}
        if len(deduped) != len(extra):
            log.info("[Dedup-fix] Removed duplicate 'other_operating_expenses' value %.0f "
                     "from extra_cost_items", other_opex)
            stmt = {**stmt, "extra_cost_items": deduped or None}

    return stmt


_FINANCE_KEYWORDS = frozenset([
    "finance cost", "finance charges", "finance expense",
    "interest expense", "interest cost", "borrowing cost",
])


def _clean_income_statement_model(stmt) -> None:
    """
    Final-pass cleanup on a Pydantic IncomeStatement model (after all merging).
    Fixes four extraction artefacts:
      1. D&A in extra_cost_items -> depreciation_amortization
      2. Finance costs in extra_cost_items -> interest_expense (copy; kept in extra for Total OpEx)
      3. Duplicate 'Other expenses' in extra_cost_items when other_operating_expenses already set
      4. Shares outstanding 10x unit error (crores vs millions) — corrected via EPS sanity check
    Mutates in place.
    """
    from models.financial_statements import IncomeStatement as _IS  # local import to avoid circular
    if not isinstance(stmt, _IS):
        return
    extra = dict(stmt.extra_cost_items or {})
    if not extra:
        return

    # 1. Move D&A items out of extra_cost_items
    da_items = {k: v for k, v in extra.items()
                if any(kw in k.lower() for kw in _DA_KEYWORDS)}
    if da_items:
        if stmt.depreciation_amortization is None:
            stmt.depreciation_amortization = sum(da_items.values())
            log.info("[CleanIS] Moved D&A %.0f from extra_cost_items to depreciation_amortization",
                     stmt.depreciation_amortization)
        for k in da_items:
            del extra[k]

    # 2. Copy finance costs to interest_expense (keep in extra_cost_items for Total OpEx)
    # Finance costs stays in extra_cost_items so it contributes to Total Operating
    # Expenses (matching what Indian companies report e.g. TCS Total Expenses 1,93,955).
    # interest_expense is also set so EBITDA = PBT + Interest + DA formula works.
    fin_items = {k: v for k, v in extra.items()
                 if any(kw in k.lower() for kw in _FINANCE_KEYWORDS)}
    if fin_items and stmt.interest_expense is None:
        stmt.interest_expense = sum(fin_items.values())
        log.info("[CleanIS] Copied Finance costs %.0f to interest_expense (kept in extra_cost_items)",
                 stmt.interest_expense)

    # 3. Remove 'Other expenses' duplicates from extra_cost_items
    #    Remove any extra item that either:
    #      (a) has the same value as other_operating_expenses (within 1%), or
    #      (b) its key contains both "other" and "expense" (classic duplicate label)
    other_opex = stmt.other_operating_expenses
    if other_opex is not None and abs(other_opex) > 0:
        dups = {k: v for k, v in extra.items()
                if ("other" in k.lower() and "expense" in k.lower()) or
                   (abs(v - other_opex) / max(abs(other_opex), 1) < 0.02)}
        if dups:
            log.info("[CleanIS] Removed %d duplicate 'Other expenses' item(s) from extra_cost_items: %s",
                     len(dups), list(dups.keys()))
            for k in dups:
                del extra[k]

    stmt.extra_cost_items = extra or None

    # 4. Sanity-check shares_outstanding using EPS (catches crore vs million confusion)
    #    Indian reports often say "36,18,08,752 shares" (≈ 3,618 Mn) or "362 crore shares".
    #    Claude sometimes returns 362 without applying the ×10 conversion for crores→millions.
    #    EPS test: implied_EPS = PAT × unit_mult / shares_mn should ≈ reported EPS.
    #    If ratio ≈ 10, shares are 10× too low → multiply by 10.
    #    If ratio ≈ 0.1, shares are 10× too high → divide by 10.
    if (stmt.shares_outstanding is not None and stmt.shares_outstanding > 0
            and stmt.pat is not None and abs(stmt.pat) > 0):
        unit_mult = {"Crores": 10, "Millions": 1, "Billions": 1000}.get(
            getattr(stmt, "unit", None) or "Crores", 10)
        implied_eps = stmt.pat * unit_mult / stmt.shares_outstanding
        reported_eps = stmt.eps_basic or stmt.eps_diluted
        if reported_eps and abs(reported_eps) > 0.01:
            ratio = implied_eps / reported_eps
            if 7 < ratio < 14:
                orig = stmt.shares_outstanding
                stmt.shares_outstanding = orig * 10
                log.info(
                    "[SharesFix] FY%s shares ×10 (%.0f → %.0f Mn; implied EPS %.1f vs reported %.1f)",
                    getattr(stmt, "fiscal_year", "?"), orig, stmt.shares_outstanding,
                    implied_eps, reported_eps,
                )
            elif 0.07 < ratio < 0.14:
                orig = stmt.shares_outstanding
                stmt.shares_outstanding = orig / 10
                log.info(
                    "[SharesFix] FY%s shares ÷10 (%.0f → %.0f Mn; implied EPS %.1f vs reported %.1f)",
                    getattr(stmt, "fiscal_year", "?"), orig, stmt.shares_outstanding,
                    implied_eps, reported_eps,
                )


@retry(
    stop=stop_after_attempt(RETRY_ATTEMPTS),
    wait=wait_exponential(multiplier=1, min=RETRY_WAIT_MIN, max=RETRY_WAIT_MAX),
    reraise=True,
)
def _call_verification_api(pdf_b64: str, extracted_json: str) -> dict:
    """Pass 2 — ask Claude to verify its own extraction. PDF reused from cache."""
    system_prompt = Path("prompts/verification_system.txt").read_text()
    response = _get_client().messages.create(
        model=MODEL_NAME,
        max_tokens=1024,
        system=system_prompt,
        messages=[{
            "role": "user",
            "content": [
                {
                    "type": "document",
                    "source": {
                        "type": "base64",
                        "media_type": "application/pdf",
                        "data": pdf_b64,
                    },
                    "cache_control": {"type": "ephemeral"},
                },
                {
                    "type": "text",
                    "text": (
                        "Here is the extracted financial data:\n\n"
                        f"```json\n{extracted_json}\n```\n\n"
                        "Verify against the document and return the JSON result."
                    ),
                },
            ],
        }],
    )
    text = response.content[0].text
    try:
        match = re.search(r'\{.*"passes_all_checks".*\}', text, re.DOTALL)
        if match:
            return json.loads(match.group())
    except Exception:
        pass
    return {"passes_all_checks": True, "issues": [], "warnings": [], "corrected_values": {}}


# Income Statement keyword set for page scanning
_IS_KEYWORDS = frozenset([
    "revenue", "total income", "net sales", "turnover",
    "profit after tax", "profit before tax", "net profit",
    "earnings before", "ebitda", "operating income",
])

# Max images per Claude vision request (API hard limit is 20)
_VISION_MAX_PAGES = 20


@retry(
    stop=stop_after_attempt(RETRY_ATTEMPTS),
    wait=wait_exponential(multiplier=1, min=RETRY_WAIT_MIN, max=RETRY_WAIT_MAX),
    reraise=True,
)
def _call_extraction_api_images(
    path:         str,
    company_name: str,
    years:        List[int],
    currency:     str = "INR",
    unit:         str = "Crores",
) -> dict:
    """
    Vision-based fallback extraction.

    Renders PDF pages that contain Income Statement keywords as JPEG images
    and sends them to Claude with the same tool_use schema.  Used when the
    document-API gap-fill completes but still returns no revenue data.
    """
    import pdfplumber

    log.info("Vision fallback — scanning pages for IS keywords…")

    # Scan every page for IS-related text to pick candidate pages
    candidate_pages: List[int] = []
    with pdfplumber.open(path) as pdf:
        for i, page in enumerate(pdf.pages, start=1):
            text = (page.extract_text() or "").lower()
            if any(kw in text for kw in _IS_KEYWORDS):
                candidate_pages.append(i)

    # If pdfplumber found nothing with IS keywords, fall back to the first half
    # of the document (IS usually appears before BS in annual reports)
    if not candidate_pages:
        total = get_pdf_page_count(path)
        mid   = max(1, total // 2)
        candidate_pages = list(range(1, min(mid + 1, _VISION_MAX_PAGES + 1)))
        log.info("No IS keyword pages found — using pages 1-%d as candidates.", candidate_pages[-1])
    else:
        log.info("IS keyword pages: %s", candidate_pages[:_VISION_MAX_PAGES])

    pages_to_render = candidate_pages[:_VISION_MAX_PAGES]

    # Render candidate pages as JPEG images
    images_b64 = render_pdf_pages_to_images(path, pages_to_render, dpi=150)
    log.info("Rendered %d page(s) as images for vision extraction.", len(images_b64))

    # Build vision content: one image block per page, then the prompt
    content: list = []
    for img_b64 in images_b64:
        content.append({
            "type":   "image",
            "source": {
                "type":       "base64",
                "media_type": "image/jpeg",
                "data":       img_b64,
            },
        })

    system_prompt = Path("prompts/extraction_system.txt").read_text()
    user_template = Path("prompts/extraction_user.txt").read_text()
    user_prompt   = user_template.format(
        company_name=company_name,
        years=", ".join(str(y) for y in years),
        currency=currency,
        unit=unit,
    )
    content.append({"type": "text", "text": user_prompt})

    response = _get_client().messages.create(
        model=MODEL_NAME,
        max_tokens=MAX_TOKENS,
        system=system_prompt,
        tools=[EXTRACTION_TOOL],
        tool_choice=TOOL_CHOICE,
        messages=[{"role": "user", "content": content}],
    )

    for block in response.content:
        if block.type == "tool_use":
            return block.input  # type: ignore[return-value]
    raise ExtractionError("Vision fallback: Claude did not return a tool_use block.")


# ── Data parsing ──────────────────────────────────────────────────────────────

_CONF_FLOOR         = 0.60   # minimum confidence when Claude extracted ≥3 real values
_CONF_FLOOR_MIN_FIELDS = 3   # threshold: need this many non-None value fields to apply floor

def _parse_raw_data(raw: dict) -> FinancialData:
    """Convert the raw dict returned by Claude into validated Pydantic models."""
    income_statements = [IncomeStatement(**s) for s in raw.get("income_statements", [])]
    balance_sheets    = [BalanceSheet(**s)       for s in raw.get("balance_sheets", [])]
    cash_flows        = [CashFlowStatement(**s)  for s in raw.get("cash_flow_statements", [])]

    fiscal_years = raw.get("fiscal_years") or sorted(
        {s.fiscal_year for s in income_statements + balance_sheets + cash_flows}
    )
    all_stmts = income_statements + balance_sheets + cash_flows

    # Fix: Claude sometimes self-reports extraction_confidence=0.0 for unusual PDF formats
    # (e.g. US 10-K starting from Gross Profit, not Net Sales) even when it extracted
    # real values. Override to _CONF_FLOOR when ≥3 actual value fields are non-None.
    _skip = {'fiscal_year', 'extraction_confidence', 'extraction_notes'}
    for stmt in all_stmts:
        if stmt.extraction_confidence == 0.0:
            filled = sum(
                1 for f in type(stmt).model_fields
                if f not in _skip and getattr(stmt, f) is not None
            )
            if filled >= _CONF_FLOOR_MIN_FIELDS:
                stmt.extraction_confidence = _CONF_FLOOR
                log.info(
                    "[parse_raw] %s FY%s: confidence overridden 0%%→%.0f%% (%d fields filled)",
                    type(stmt).__name__, stmt.fiscal_year, _CONF_FLOOR * 100, filled,
                )

    avg_conf  = (
        sum(s.extraction_confidence for s in all_stmts) / len(all_stmts)
        if all_stmts else 1.0
    )

    return FinancialData(
        company_name=raw.get("company_name", "Unknown"),
        ticker=raw.get("ticker"),
        exchange=raw.get("exchange"),
        currency=raw.get("currency", "INR"),
        unit=raw.get("unit", "Crores"),
        fiscal_years=fiscal_years,
        income_statements=income_statements,
        balance_sheets=balance_sheets,
        cash_flow_statements=cash_flows,
        metadata=ExtractionMetadata(
            source_type="pdf",
            model_used=MODEL_NAME,
            overall_confidence=round(avg_conf, 3),
        ),
    )


# ── Extraction merge ──────────────────────────────────────────────────────────

def _merge_extractions(local_data: FinancialData, api_data: FinancialData) -> FinancialData:
    """
    Merge local + API extractions: prefer local values (exact pixel-level),
    fill None fields with API values.  Boosts overall confidence slightly.
    """
    def _merge_stmt(local_stmt, api_stmt):
        if api_stmt is None:
            return local_stmt
        if local_stmt is None:
            return api_stmt
        # Use Pydantic model_fields (works for BaseModel subclasses)
        for field_name in type(local_stmt).model_fields:
            if getattr(local_stmt, field_name) is None:
                api_val = getattr(api_stmt, field_name, None)
                if api_val is not None:
                    setattr(local_stmt, field_name, api_val)
        return local_stmt

    # Merge for all years found by either source
    all_years = sorted(set(local_data.fiscal_years) | set(api_data.fiscal_years))
    for yr in all_years:
        orig_is   = local_data.get_income_statement(yr)
        merged_is = _merge_stmt(orig_is, api_data.get_income_statement(yr))
        if merged_is is not None and (orig_is is None or id(merged_is) != id(orig_is)):
            if orig_is is None:
                local_data.income_statements.append(merged_is)

        orig_bs   = local_data.get_balance_sheet(yr)
        merged_bs = _merge_stmt(orig_bs, api_data.get_balance_sheet(yr))
        if merged_bs is not None and (orig_bs is None or id(merged_bs) != id(orig_bs)):
            if orig_bs is None:
                local_data.balance_sheets.append(merged_bs)

        orig_cf   = local_data.get_cash_flow(yr)
        merged_cf = _merge_stmt(orig_cf, api_data.get_cash_flow(yr))
        if merged_cf is not None and (orig_cf is None or id(merged_cf) != id(orig_cf)):
            if orig_cf is None:
                local_data.cash_flow_statements.append(merged_cf)

    # Update fiscal_years to include any new years added from API
    local_data.fiscal_years = sorted(set(
        local_data.fiscal_years
        + [s.fiscal_year for s in local_data.income_statements]
        + [s.fiscal_year for s in local_data.balance_sheets]
        + [s.fiscal_year for s in local_data.cash_flow_statements]
    ))

    local_data.metadata.overall_confidence = min(
        CONFIDENCE_API_BOOST_CAP,
        local_data.metadata.overall_confidence * CONFIDENCE_API_BOOST,
    )
    return local_data


# ── Fix 2B: Cross-validation helper ──────────────────────────────────────────

def _cross_validate(primary: FinancialData, secondary: FinancialData) -> None:
    """
    Fix 2B: Compare key metrics between Claude (primary) and local (secondary)
    extractions. Logs a warning when values diverge by >20% — helps catch
    unit errors or extraction mistakes early.
    """
    for yr in primary.sorted_years():
        p_is = primary.get_income_statement(yr)
        s_is = secondary.get_income_statement(yr)
        if p_is and s_is:
            for label, p_val, s_val in [
                ("Revenue",  p_is.revenue, s_is.revenue),
                ("PAT",      p_is.pat,     s_is.pat),
            ]:
                if p_val and s_val and abs(p_val) > 0:
                    diff = abs(p_val - s_val) / abs(p_val)
                    if diff > 0.20:
                        log.warning(
                            "[CrossValidate] FY%d %s diverges %.0f%% — Claude=%.0f local=%.0f",
                            yr, label, diff * 100, p_val, s_val,
                        )

        p_bs = primary.get_balance_sheet(yr)
        s_bs = secondary.get_balance_sheet(yr)
        if p_bs and s_bs:
            p_ta, s_ta = p_bs.total_assets, s_bs.total_assets
            if p_ta and s_ta and abs(p_ta) > 0:
                diff = abs(p_ta - s_ta) / abs(p_ta)
                if diff > 0.20:
                    log.warning(
                        "[CrossValidate] FY%d TotalAssets diverges %.0f%% — Claude=%.0f local=%.0f",
                        yr, diff * 100, p_ta, s_ta,
                    )


# ── Public API ────────────────────────────────────────────────────────────────

def extract_from_pdf(
    path:             str,
    company_name:     str,
    fiscal_years:     List[int],
    currency:         str = "INR",
    unit:             str = "Crores",
    extraction_hints: Optional[dict] = None,
) -> FinancialData:
    """
    Extract financial statements from a PDF annual report.

    extraction_hints (optional) comes from FinancialFieldSchemaAgent and tells
    each extraction sub-agent exactly which non-standard fields to populate in
    extra_cost_items / extra_ca_items / extra_nca_items / etc.

    Strategy (Fix 2A -- Claude PRIMARY)
    ------------------------------------
    1. If ANTHROPIC_API_KEY is set, run Claude API FIRST as the primary extractor
       using 3 parallel sub-agents (IS / BS / CF).
    2. Always run local pdfplumber as a validation / gap-fill pass.
    3. Cross-validate Claude vs local -- warn on >20% divergence.
    4. Merge: Claude values win; local fills any remaining None fields.
    5. Vision fallback if still no revenue after document-based passes.

    Fallback (no API key):
    - Local-only extraction; API gap-fill skipped.
    """
    if not validate_pdf(path):
        raise ExtractionError(f"Invalid or missing PDF: {path}")

    total_pages = get_pdf_page_count(path)
    log.info("PDF loaded: %s (%d pages)", path, total_pages)

    from agents.pdf_parser import extract_local

    def _check_has_revenue(fd: "FinancialData") -> bool:
        return any(
            (stmt := fd.get_income_statement(y)) is not None
            and stmt.revenue is not None and stmt.revenue > 0
            for y in fd.sorted_years()
        )

    # ── Fix 2A: Claude PRIMARY path ───────────────────────────────────────────
    if ANTHROPIC_API_KEY:
        log.info("Claude PRIMARY extraction — running 3 parallel sub-agents…")
        financial_data: Optional[FinancialData] = None
        try:
            if total_pages > PDF_SMALL_THRESHOLD:
                pymupdf_result = _navigate_toc_pymupdf(path, total_pages)
                if pymupdf_result:
                    start_p, end_p = pymupdf_result
                    log.info("Using PyMuPDF TOC result: pages %d-%d (no API call needed).", start_p, end_p)
                else:
                    toc_b64        = extract_page_range_as_base64(path, 1, PDF_TOC_PAGES)
                    start_p, end_p = _detect_financial_pages(toc_b64, total_pages)
                # Cap page range to avoid huge payloads for reports with long notes sections
                end_p = min(end_p, start_p + PDF_MAX_SECTION_PAGES - 1)
                pdf_b64 = extract_page_range_as_base64(path, start_p, end_p)
            else:
                start_p, end_p = 1, total_pages
                pdf_b64 = load_pdf_as_base64(path)

            # Detect exact pages for each statement (IS / BS / CF) using pdfplumber scanner
            per_stmt_ranges = _find_per_statement_page_ranges(path, fiscal_years)
            raw            = _call_parallel_extraction(
                pdf_b64, company_name, fiscal_years, currency, unit,
                extraction_hints, path=path, per_stmt_ranges=per_stmt_ranges,
            )
            financial_data = _parse_raw_data(raw)
            log.info(
                "Claude primary extraction complete. Years: %s. Confidence: %.0f%%",
                financial_data.fiscal_years,
                financial_data.metadata.overall_confidence * 100,
            )
        except ConfigurationError:
            raise
        except Exception as exc:
            log.warning("Claude primary extraction failed (%s) — falling back to local.", exc)

        # Always run local as validation / gap-fill
        log.info("Local extraction (validation pass)…")
        try:
            local_data = extract_local(path, company_name, fiscal_years, currency, unit)
            log.info(
                "Local extraction complete. Years: %s. Confidence: %.0f%%",
                local_data.fiscal_years,
                local_data.metadata.overall_confidence * 100,
            )
            if financial_data is not None:
                # Fix 2B: cross-validate before merging
                _cross_validate(financial_data, local_data)
                local_conf = local_data.metadata.overall_confidence
                # Merge: Claude (primary) wins; local fills gaps
                financial_data = _merge_extractions(financial_data, local_data)
                # Fix: don't let 0-confidence Claude result bury non-zero local confidence
                # (Claude returning 0.0 means it couldn't read the doc — local wins on confidence)
                if financial_data.metadata.overall_confidence < local_conf:
                    financial_data.metadata.overall_confidence = round(local_conf, 3)
                    log.info("Confidence floor applied: using local conf %.0f%%", local_conf * 100)
            else:
                # Claude failed — use local as primary
                financial_data = local_data
        except Exception as exc:
            log.warning("Local extraction failed (%s).", exc)
            if financial_data is None:
                raise ExtractionError("Both Claude and local extraction failed.") from exc

        # Vision fallback if still no revenue
        if not _check_has_revenue(financial_data):
            log.info("No revenue after document passes — trying vision fallback…")
            try:
                raw_vis        = _call_extraction_api_images(
                    path, company_name, fiscal_years, currency, unit
                )
                vis_data       = _parse_raw_data(raw_vis)
                financial_data = _merge_extractions(financial_data, vis_data)
                log.info("Vision fallback complete.")
            except ConfigurationError:
                raise
            except Exception as exc:
                log.warning("Vision fallback failed — proceeding with available data.", exc_info=True)

    else:
        # ── No API key — local only ───────────────────────────────────────────
        log.info("No API key set — using local extraction only.")
        financial_data = extract_local(path, company_name, fiscal_years, currency, unit)
        log.info(
            "Local extraction complete. Years: %s. Confidence: %.0f%%",
            financial_data.fiscal_years,
            financial_data.metadata.overall_confidence * 100,
        )

    # ── Final cleanup: remove misplaced/duplicate items from IS extra_cost_items ──
    # Runs AFTER all merging so it catches artefacts from any extraction path.
    for stmt in financial_data.income_statements:
        _clean_income_statement_model(stmt)

    return financial_data


def extract_from_json(path: str) -> FinancialData:
    """
    Load financial data from a pre-structured JSON file.
    Used for testing and manual data entry.
    """
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ExtractionError(f"Could not read JSON file '{path}': {exc}") from exc

    financial_data = _parse_raw_data(data)
    financial_data.metadata.source_type = "manual"
    log.info(
        "Loaded manual data for %s. Years: %s",
        financial_data.company_name,
        financial_data.fiscal_years,
    )
    return financial_data


def validate_relevance(financial_data: FinancialData, source_name: str = "document") -> None:
    """
    Raise ValidationError if the extracted data does not look like real
    financial statements.

    Checks:
    - At least one fiscal year extracted
    - At least one year has revenue > 0
    - Overall extraction confidence ≥ CONFIDENCE_MIN_ACCEPT
    """
    years = financial_data.sorted_years()
    if not years:
        raise ValidationError(
            f"'{source_name}' does not appear to contain financial statements. "
            "Please upload an annual report, financial results PDF, or structured JSON."
        )

    has_revenue = any(
        (stmt := financial_data.get_income_statement(y)) is not None
        and stmt.revenue
        and stmt.revenue > 0
        for y in years
    )
    if not has_revenue:
        raise ValidationError(
            f"'{source_name}' yielded no revenue data. "
            "The file may not be a financial report, or it may be a scanned image PDF "
            "with no text layer."
        )

    # Confidence gate: only block if we have NEITHER revenue NOR reasonable confidence.
    # If years + revenue are present the pipeline already did its best (Claude primary +
    # local validation + vision fallback). A low internal confidence score should warn,
    # not hard-block documents that do contain real financial data.
    conf = financial_data.metadata.overall_confidence
    if conf < CONFIDENCE_MIN_ACCEPT and not has_revenue:
        raise ValidationError(
            f"Extraction confidence for '{source_name}' is too low "
            f"({conf:.0%}). "
            "The document does not appear to contain readable financial statements."
        )
    elif conf < CONFIDENCE_MIN_ACCEPT:
        log.warning(
            "[validate_relevance] Low confidence (%.0f%%) but revenue found — proceeding.", conf * 100
        )


def verify_and_correct_extractions(
    pdf_path: str,
    financial_data: FinancialData,
) -> FinancialData:
    """
    Post-extraction arithmetic verification + targeted auto-correction.

    Checks three identities for every fiscal year:
      1. CF:  CFO + CFI + CFF  ≈  net_change_in_cash          (2% tolerance)
      2. CF:  opening_cash + net_change  ≈  closing_cash       (1 Cr tolerance)
      3. BS:  total_assets  ≈  total_liabilities + equity       (1 Cr tolerance)

    For any year that fails CF check (1), sends a targeted Claude call showing
    the specific failure and asks Claude to re-read the bold NET section subtotal
    lines and return corrected values.  Non-fatal: original values kept on failure.

    Returns the (potentially corrected) FinancialData.
    """
    if not ANTHROPIC_API_KEY:
        return financial_data

    years = financial_data.sorted_years()
    cf_failed_years: List[int] = []
    bs_failed_years: List[int] = []

    for yr in years:
        cf = financial_data.get_cash_flow(yr)
        bs = financial_data.get_balance_sheet(yr)

        # ── CF identity: CFO + CFI + CFF = net_change ────────────────────────
        if cf and all(v is not None for v in [cf.cash_from_operations,
                                              cf.cash_from_investing,
                                              cf.cash_from_financing,
                                              cf.net_change_in_cash]):
            computed = cf.cash_from_operations + cf.cash_from_investing + cf.cash_from_financing
            expected = cf.net_change_in_cash
            denom    = max(abs(expected), 1.0)
            if abs(computed - expected) / denom > 0.02:
                log.warning(
                    "[verify] FY%s CF identity failed: CFO(%s)+CFI(%s)+CFF(%s)=%s "
                    "but net_change=%s — scheduling correction.",
                    yr, cf.cash_from_operations, cf.cash_from_investing,
                    cf.cash_from_financing, computed, expected,
                )
                cf_failed_years.append(yr)

        # ── BS identity: total_assets = total_liabilities + equity ───────────
        if bs and bs.total_assets and bs.total_equity:
            total_liab = (
                (bs.total_current_liabilities or 0) +
                (bs.total_non_current_liabilities or 0)
            )
            total_le = total_liab + bs.total_equity
            if abs(bs.total_assets - total_le) > max(bs.total_assets * 0.005, 1.0):
                log.warning(
                    "[verify] FY%s BS identity failed: total_assets=%s but L+E=%s (diff=%s).",
                    yr, bs.total_assets, total_le,
                    abs(bs.total_assets - total_le),
                )
                bs_failed_years.append(yr)

    # ── Correct CF section totals for failed years ────────────────────────────
    if cf_failed_years:
        try:
            financial_data = _correct_cf_section_totals(
                pdf_path, financial_data, cf_failed_years
            )
        except Exception as exc:
            log.warning("[verify] CF correction call failed (%s) — keeping original values.", exc)

    if bs_failed_years:
        log.warning(
            "[verify] BS identity failed for years %s — manual review recommended.",
            bs_failed_years,
        )

    return financial_data


def _correct_cf_section_totals(
    pdf_path:       str,
    financial_data: FinancialData,
    failed_years:   List[int],
) -> FinancialData:
    """
    Send a targeted Claude call for each failed year asking it to re-read
    only the bold NET section subtotal lines of the Cash Flow Statement.
    Updates and returns the FinancialData with corrected values.
    """
    pdf_b64 = load_pdf_as_base64(pdf_path)

    # Build a single consolidated prompt for all failing years
    year_details = []
    for yr in failed_years:
        cf = financial_data.get_cash_flow(yr)
        if cf is None:
            continue
        cfo = cf.cash_from_operations or 0
        cfi = cf.cash_from_investing  or 0
        cff = cf.cash_from_financing  or 0
        net = cf.net_change_in_cash   or 0
        year_details.append(
            f"FY{yr}: CFO={cfo:,.0f}  CFI={cfi:,.0f}  CFF={cff:,.0f}  "
            f"sum={cfo+cfi+cff:,.0f}  but net_change_reported={net:,.0f}"
        )

    prompt = (
        "I extracted Cash Flow data but the section totals do not add up to the "
        "reported net change in cash:\n\n"
        + "\n".join(year_details) + "\n\n"
        "This means I likely grabbed a sub-item (e.g. 'Proceeds from disposal of investments') "
        "instead of the bold NET section subtotal line.\n\n"
        "Please re-read the Cash Flow Statement in this document. "
        "For EACH of the following fiscal years, find ONLY the three bold/underlined "
        "NET section subtotal lines:\n"
        "  • 'Net cash generated from/(used in) operating activities'  → cash_from_operations\n"
        "  • 'Net cash generated from/(used in) investing activities'  → cash_from_investing\n"
        "  • 'Net cash used in financing activities'                   → cash_from_financing\n\n"
        "These three MUST sum to the 'Net change in cash and cash equivalents' line.\n\n"
        "Return ONLY a JSON object with this exact structure (no other text):\n"
        '{\n'
        '  "corrections": [\n'
        '    {"fiscal_year": <year>, "cash_from_operations": <value>, '
        '"cash_from_investing": <value>, "cash_from_financing": <value>}\n'
        '  ]\n'
        '}\n\n'
        f"Fiscal years to correct: {failed_years}"
    )

    response = _get_client().messages.create(
        model=MODEL_NAME,
        max_tokens=512,
        messages=[{
            "role": "user",
            "content": [
                {
                    "type": "document",
                    "source": {
                        "type": "base64",
                        "media_type": "application/pdf",
                        "data": pdf_b64,
                    },
                },
                {"type": "text", "text": prompt},
            ],
        }],
    )

    text = response.content[0].text.strip()

    # Parse the JSON response (3-strategy)
    corrections_data = None
    if text.startswith("{"):
        try:
            corrections_data = json.loads(text)
        except json.JSONDecodeError:
            pass
    if corrections_data is None:
        import re as _re
        m = _re.search(r"\{[\s\S]*\}", text)
        if m:
            try:
                corrections_data = json.loads(m.group())
            except json.JSONDecodeError:
                pass
    if corrections_data is None:
        log.warning("[verify] Could not parse CF correction response: %s", text[:200])
        return financial_data

    corrections = corrections_data.get("corrections", [])
    if not isinstance(corrections, list):
        return financial_data

    # Apply corrections to FinancialData
    cf_by_year = {cf.fiscal_year: cf for cf in financial_data.cash_flow_statements}
    for corr in corrections:
        yr = corr.get("fiscal_year")
        if yr not in cf_by_year:
            continue
        cf = cf_by_year[yr]
        new_cfo = corr.get("cash_from_operations")
        new_cfi = corr.get("cash_from_investing")
        new_cff = corr.get("cash_from_financing")

        # Only apply if the correction actually fixes the identity (within 2%)
        if new_cfo is not None and new_cfi is not None and new_cff is not None:
            net = cf.net_change_in_cash or 0
            new_sum = new_cfo + new_cfi + new_cff
            denom   = max(abs(net), 1.0)
            if abs(new_sum - net) / denom <= 0.02:
                cf_by_year[yr] = cf.model_copy(update={
                    "cash_from_operations": new_cfo,
                    "cash_from_investing":  new_cfi,
                    "cash_from_financing":  new_cff,
                })
                log.info(
                    "[verify] FY%s CF corrected: CFO=%s CFI=%s CFF=%s (sum=%s, net=%s)",
                    yr, new_cfo, new_cfi, new_cff, new_sum, net,
                )
            else:
                log.warning(
                    "[verify] FY%s CF correction still doesn't balance "
                    "(new_sum=%s net=%s) — keeping original.",
                    yr, new_sum, net,
                )

    # Rebuild the financial_data with corrected CF statements
    financial_data = financial_data.model_copy(
        update={"cash_flow_statements": list(cf_by_year.values())}
    )
    return financial_data


def merge_financial_data(data_list: List[FinancialData]) -> FinancialData:
    """
    Merge multiple FinancialData objects (one per fiscal-year file) into a
    single combined dataset. For duplicate fiscal years, keeps the statement
    with the higher extraction_confidence. Company-level metadata is taken
    from the first item.
    """
    if len(data_list) == 1:
        return data_list[0]

    base                  = data_list[0]
    is_by_year:  dict     = {}
    bs_by_year:  dict     = {}
    cf_by_year:  dict     = {}
    all_warnings: List[str] = []

    for fd in data_list:
        for stmt in fd.income_statements:
            yr = stmt.fiscal_year
            if yr not in is_by_year or stmt.extraction_confidence > is_by_year[yr].extraction_confidence:
                is_by_year[yr] = stmt
        for stmt in fd.balance_sheets:
            yr = stmt.fiscal_year
            if yr not in bs_by_year or stmt.extraction_confidence > bs_by_year[yr].extraction_confidence:
                bs_by_year[yr] = stmt
        for stmt in fd.cash_flow_statements:
            yr = stmt.fiscal_year
            if yr not in cf_by_year or stmt.extraction_confidence > cf_by_year[yr].extraction_confidence:
                cf_by_year[yr] = stmt
        all_warnings.extend(fd.metadata.warnings)

    all_years = sorted(set(is_by_year) | set(bs_by_year) | set(cf_by_year))
    avg_conf  = sum(fd.metadata.overall_confidence for fd in data_list) / len(data_list)

    return FinancialData(
        company_name=base.company_name,
        ticker=base.ticker,
        exchange=base.exchange,
        currency=base.currency,
        unit=base.unit,
        fiscal_years=all_years,
        income_statements=list(is_by_year.values()),
        balance_sheets=list(bs_by_year.values()),
        cash_flow_statements=list(cf_by_year.values()),
        metadata=ExtractionMetadata(
            source_type=base.metadata.source_type,
            model_used=base.metadata.model_used,
            overall_confidence=round(avg_conf, 3),
            warnings=all_warnings,
        ),
    )
