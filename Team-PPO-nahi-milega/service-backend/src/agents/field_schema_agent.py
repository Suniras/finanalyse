"""
Field Schema Sub-Agent
======================

Responsible ONLY for identifying which fields exist in a company's financial
statements. Does NOT extract numerical values.

This sub-agent runs as Step 0 in the pipeline, before any value extraction.
Its output (FinancialFieldSchema) is consumed by:

  1. extractor.py  -- enriches Claude extraction prompts with specific field
                       names so the extraction agents know exactly what to
                       populate in extra_cost_items / extra_nca_items / etc.

  2. app.py        -- passes the schema to _step_extract so every downstream
                       extraction sub-agent receives targeted hints.

Agent interaction model
-----------------------
  FieldSchemaAgent (Step 0)  ->  identifies fields
  ExtractorAgent   (Step 1)  ->  reads schema hints, populates extra_* dicts
  ExcelBuilder     (Step 2)  ->  writes extra_* dicts into spare rows

The schema is the single source of truth for which non-standard fields exist.
"""
from __future__ import annotations

import base64
import logging
from dataclasses import dataclass, field
from typing import Dict, List, Optional

log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Public data classes
# ---------------------------------------------------------------------------

@dataclass
class FieldDef:
    """A single discovered field / line-item from a financial statement."""
    name: str                              # label as it appears in the report
    extra_bucket: str                      # which extra_* dict this maps to
    level: int = 1                         # 1=line item, 2=subtotal, 3=total
    is_deduction: bool = False             # True for costs shown as positive
    standard_mapping: Optional[str] = None # maps to a known Pydantic field


@dataclass
class StatementFieldSchema:
    """Discovered fields for one statement type."""
    statement_type: str                    # "income_statement" | "balance_sheet" | "cash_flow"
    fields: List[FieldDef] = field(default_factory=list)


@dataclass
class FinancialFieldSchema:
    """
    Complete output of FinancialFieldSchemaAgent.

    Provides ordered lists of extra field labels per bucket and convenience
    methods for exporting extraction hints consumed by extractor.py.
    """
    income_statement: StatementFieldSchema = field(
        default_factory=lambda: StatementFieldSchema("income_statement"))
    balance_sheet: StatementFieldSchema = field(
        default_factory=lambda: StatementFieldSchema("balance_sheet"))
    cash_flow: StatementFieldSchema = field(
        default_factory=lambda: StatementFieldSchema("cash_flow"))

    # ---- Convenience properties ------------------------------------------------

    @property
    def extra_cost_items_labels(self) -> List[str]:
        return [f.name for f in self.income_statement.fields
                if f.extra_bucket == "extra_cost_items"]

    @property
    def extra_below_ebit_labels(self) -> List[str]:
        return [f.name for f in self.income_statement.fields
                if f.extra_bucket == "extra_below_ebit_items"]

    @property
    def extra_ca_labels(self) -> List[str]:
        return [f.name for f in self.balance_sheet.fields
                if f.extra_bucket == "extra_ca_items"]

    @property
    def extra_nca_labels(self) -> List[str]:
        return [f.name for f in self.balance_sheet.fields
                if f.extra_bucket == "extra_nca_items"]

    @property
    def extra_cl_labels(self) -> List[str]:
        return [f.name for f in self.balance_sheet.fields
                if f.extra_bucket == "extra_cl_items"]

    @property
    def extra_ncl_labels(self) -> List[str]:
        return [f.name for f in self.balance_sheet.fields
                if f.extra_bucket == "extra_ncl_items"]

    @property
    def extra_cfo_labels(self) -> List[str]:
        return [f.name for f in self.cash_flow.fields
                if f.extra_bucket == "extra_cfo_items"]

    def to_extraction_hints(self) -> Dict[str, List[str]]:
        """
        Returns a dict consumed by extractor._call_statement_agent().
        Keys match the extra_* field names on the Pydantic models.
        Empty lists are omitted so prompts stay concise.
        """
        raw = {
            "extra_cost_items":       self.extra_cost_items_labels,
            "extra_below_ebit_items": self.extra_below_ebit_labels,
            "extra_ca_items":         self.extra_ca_labels,
            "extra_nca_items":        self.extra_nca_labels,
            "extra_cl_items":         self.extra_cl_labels,
            "extra_ncl_items":        self.extra_ncl_labels,
            "extra_cfo_items":        self.extra_cfo_labels,
        }
        return {k: v for k, v in raw.items() if v}

    def to_dict(self) -> dict:
        """Serialisable representation for logging / storage."""
        return {
            "income_statement": {
                "extra_cost_items":       self.extra_cost_items_labels,
                "extra_below_ebit_items": self.extra_below_ebit_labels,
            },
            "balance_sheet": {
                "extra_ca_items":  self.extra_ca_labels,
                "extra_nca_items": self.extra_nca_labels,
                "extra_cl_items":  self.extra_cl_labels,
                "extra_ncl_items": self.extra_ncl_labels,
            },
            "cash_flow": {
                "extra_cfo_items": self.extra_cfo_labels,
            },
        }

    def is_empty(self) -> bool:
        return not any(self.to_extraction_hints().values())


# ---------------------------------------------------------------------------
# Claude API tool schema
# ---------------------------------------------------------------------------

_SCHEMA_TOOL = {
    "name": "identify_financial_fields",
    "description": (
        "Identify ALL non-standard line items present in the financial statements. "
        "Standard items (revenue, COGS, employee expenses, D&A, EBIT, interest, tax, "
        "PAT, PP&E, CWIP, inventory, receivables, cash, borrowings, payables, equity) "
        "are already handled. Only identify items BEYOND those standard fields. "
        "Do NOT extract numerical values -- only identify field names."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "income_statement_extra_cost_items": {
                "type": "array",
                "description": (
                    "Cost/expense line items in the Income Statement that are NOT "
                    "standard COGS, employee expenses, or other operating expenses. "
                    "Examples: 'Power and Fuel', 'Stores and Spares Consumed', "
                    "'Repairs and Maintenance', 'O&M Expenses', 'Transmission Charges', "
                    "'Insurance', 'Rates and Taxes', 'Purchase of Stock-in-Trade'."
                ),
                "items": {"type": "string"},
            },
            "income_statement_below_ebit_extras": {
                "type": "array",
                "description": (
                    "Line items BELOW EBIT that are NOT standard interest expense "
                    "or tax. Examples: 'Exceptional Items', "
                    "'Share of Profit/(Loss) of Associates', "
                    "'Profit from Discontinued Operations', 'Impairment of Goodwill'."
                ),
                "items": {"type": "string"},
            },
            "balance_sheet_extra_current_assets": {
                "type": "array",
                "description": (
                    "Current asset line items NOT in the standard set (cash, "
                    "short-term investments, receivables, inventory, other current assets). "
                    "Examples: 'Contract Assets', 'Unbilled Revenue', "
                    "'Assets held for Sale', 'Advance Tax (Net)'."
                ),
                "items": {"type": "string"},
            },
            "balance_sheet_extra_non_current_assets": {
                "type": "array",
                "description": (
                    "Non-current asset line items NOT in the standard set (PP&E, CWIP, "
                    "intangibles, goodwill, LT investments, ROU assets, DTA, other NCA). "
                    "Examples: 'Capital Advances', 'Non-Current Bank Balances', "
                    "'Financial Assets - Loans (NC)', 'Income Tax Assets (Net)'."
                ),
                "items": {"type": "string"},
            },
            "balance_sheet_extra_current_liabilities": {
                "type": "array",
                "description": (
                    "Current liability items NOT in the standard set (ST borrowings, "
                    "payables, other current liabilities). "
                    "Examples: 'Lease Liabilities - Current', 'Contract Liabilities', "
                    "'Advance from Customers', 'Current Provisions'."
                ),
                "items": {"type": "string"},
            },
            "balance_sheet_extra_non_current_liabilities": {
                "type": "array",
                "description": (
                    "Non-current liability items NOT in the standard set (LT debt, "
                    "DT liabilities, other NCL). "
                    "Examples: 'Lease Liabilities - Non-Current', 'Non-Current Provisions', "
                    "'Deferred Government Grants', 'Liability Component of Compound Instruments'."
                ),
                "items": {"type": "string"},
            },
            "cash_flow_extra_cfo_items": {
                "type": "array",
                "description": (
                    "Operating cash flow adjustments NOT in the standard set "
                    "(net income, D&A, working capital changes, other operating). "
                    "Examples: 'Finance Costs Adjusted in CFO', 'Share-Based Compensation', "
                    "'Unrealised Foreign Exchange Loss/(Gain)', 'Allowance for Doubtful Debts', "
                    "'Impairment of Assets'."
                ),
                "items": {"type": "string"},
            },
        },
        "required": [
            "income_statement_extra_cost_items",
            "income_statement_below_ebit_extras",
            "balance_sheet_extra_current_assets",
            "balance_sheet_extra_non_current_assets",
            "balance_sheet_extra_current_liabilities",
            "balance_sheet_extra_non_current_liabilities",
            "cash_flow_extra_cfo_items",
        ],
    },
}

_SYSTEM_PROMPT = (
    "You are a financial statement field analyst. "
    "Your ONLY job is to identify which non-standard line items appear in the "
    "financial statements shown. Do NOT extract numerical values. "
    "Focus on items that go beyond basic Revenue, COGS, Employees, D&A, EBIT, "
    "Interest, Tax, PAT, PP&E, Inventory, Cash, Borrowings, Payables, and Equity. "
    "Always call the identify_financial_fields tool."
)


# ---------------------------------------------------------------------------
# Agent class
# ---------------------------------------------------------------------------

class FinancialFieldSchemaAgent:
    """
    Sub-agent for financial field discovery.

    Step 0 in the pipeline -- runs before value extraction.

    This agent:
      1. Reads one or more company PDF files (images of key pages)
      2. Identifies all non-standard line items across IS / BS / CF
      3. Returns FinancialFieldSchema with ordered labels per bucket
      4. The schema is passed downstream to extraction sub-agents as hints

    Non-fatal: any failure returns an empty schema; extraction continues normally.

    Usage::

        agent  = FinancialFieldSchemaAgent()
        schema = agent.run(pdf_paths=["file1.pdf", "file2.pdf"], company_name="Tata Power")
        hints  = schema.to_extraction_hints()   # passed to extractor.py
    """

    def __init__(self) -> None:
        self._client = None  # lazy-initialised on first use

    # ------------------------------------------------------------------ public

    def locate_source_statement(self, pdf_paths: List[str]) -> Optional[str]:
        """
        Return the PDF path most likely to contain complete financial statements.
        Prefers the most recent file (last in a sorted list).
        """
        if not pdf_paths:
            return None
        return sorted(pdf_paths)[-1]

    def identify_all_fields(
        self,
        pdf_path: str,
        company_name: str = "",
        fiscal_year: Optional[int] = None,
    ) -> FinancialFieldSchema:
        """
        Read one PDF and return a FinancialFieldSchema for that file.
        Non-fatal: returns empty schema on any error.
        """
        try:
            return self._run_schema_extraction(pdf_path, company_name, fiscal_year)
        except Exception as exc:
            log.warning("[FieldSchemaAgent] Field discovery failed for %s: %s", pdf_path, exc)
            return FinancialFieldSchema()

    def build_field_hierarchy(
        self, schema: FinancialFieldSchema
    ) -> Dict[str, Dict[str, List[str]]]:
        """
        Return a nested dict showing field hierarchy per statement and bucket.
        Used for logging / debugging; not required downstream.
        """
        return {
            "income_statement": {
                "extra_cost_items":       schema.extra_cost_items_labels,
                "extra_below_ebit_items": schema.extra_below_ebit_labels,
            },
            "balance_sheet": {
                "extra_ca_items":  schema.extra_ca_labels,
                "extra_nca_items": schema.extra_nca_labels,
                "extra_cl_items":  schema.extra_cl_labels,
                "extra_ncl_items": schema.extra_ncl_labels,
            },
            "cash_flow": {
                "extra_cfo_items": schema.extra_cfo_labels,
            },
        }

    def build_dynamic_excel_schema(
        self, schema: FinancialFieldSchema
    ) -> Dict[str, Dict[str, List[str]]]:
        """
        Return the structure that excel_builder.py should pre-allocate as spare rows.
        Keys match the _EXTRA_*_START / _EXTRA_*_MAX constants in excel_builder.py.
        """
        return {
            "IS_cost_rows":      schema.extra_cost_items_labels,
            "IS_prof_rows":      schema.extra_below_ebit_labels,
            "BS_ca_rows":        schema.extra_ca_labels,
            "BS_nca_rows":       schema.extra_nca_labels,
            "BS_cl_rows":        schema.extra_cl_labels,
            "BS_ncl_rows":       schema.extra_ncl_labels,
            "CF_cfo_rows":       schema.extra_cfo_labels,
        }

    def publish_schema_for_other_agents(
        self, schema: FinancialFieldSchema
    ) -> Dict[str, List[str]]:
        """
        Return extraction hints dict consumable by extraction sub-agents.
        This is the handshake between FieldSchemaAgent and ExtractorAgent.
        """
        return schema.to_extraction_hints()

    def run(
        self,
        pdf_paths: List[str],
        company_name: str = "",
        fiscal_years: Optional[List[int]] = None,
    ) -> FinancialFieldSchema:
        """
        Main entry point. Analyses up to 2 PDFs and merges their schemas.
        Returns an empty FinancialFieldSchema on any failure (non-fatal).
        """
        if not pdf_paths:
            return FinancialFieldSchema()

        # Use first two PDFs at most (enough to discover all field variants)
        targets = pdf_paths[:2]
        schemas: List[FinancialFieldSchema] = []

        for i, path in enumerate(targets):
            fy = (fiscal_years[i] if fiscal_years and i < len(fiscal_years) else None)
            s  = self.identify_all_fields(path, company_name, fy)
            if not s.is_empty():
                schemas.append(s)

        if not schemas:
            return FinancialFieldSchema()

        merged = FinancialFieldSchemaAgent.merge_schemas(schemas)
        log.info(
            "[FieldSchemaAgent] Discovered: IS_cost=%d, IS_below_ebit=%d, "
            "CA=%d, NCA=%d, CL=%d, NCL=%d, CFO=%d extra field(s)",
            len(merged.extra_cost_items_labels),
            len(merged.extra_below_ebit_labels),
            len(merged.extra_ca_labels),
            len(merged.extra_nca_labels),
            len(merged.extra_cl_labels),
            len(merged.extra_ncl_labels),
            len(merged.extra_cfo_labels),
        )
        return merged

    # ------------------------------------------------------------ static helpers

    @staticmethod
    def merge_schemas(schemas: List[FinancialFieldSchema]) -> FinancialFieldSchema:
        """
        Union of all discovered fields across multiple PDFs.
        Field order preserved; duplicates suppressed.
        """
        merged = FinancialFieldSchema()
        seen: Dict[str, set] = {
            "extra_cost_items":       set(),
            "extra_below_ebit_items": set(),
            "extra_ca_items":         set(),
            "extra_nca_items":        set(),
            "extra_cl_items":         set(),
            "extra_ncl_items":        set(),
            "extra_cfo_items":        set(),
        }

        for schema in schemas:
            for fdef in schema.income_statement.fields:
                if fdef.name not in seen[fdef.extra_bucket]:
                    seen[fdef.extra_bucket].add(fdef.name)
                    merged.income_statement.fields.append(fdef)
            for fdef in schema.balance_sheet.fields:
                if fdef.name not in seen[fdef.extra_bucket]:
                    seen[fdef.extra_bucket].add(fdef.name)
                    merged.balance_sheet.fields.append(fdef)
            for fdef in schema.cash_flow.fields:
                if fdef.name not in seen[fdef.extra_bucket]:
                    seen[fdef.extra_bucket].add(fdef.name)
                    merged.cash_flow.fields.append(fdef)

        return merged

    # ------------------------------------------------------------------ private

    def _get_client(self):
        if self._client is None:
            import anthropic
            from config.settings import ANTHROPIC_API_KEY
            if not ANTHROPIC_API_KEY:
                raise RuntimeError("ANTHROPIC_API_KEY not set")
            self._client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
        return self._client

    def _run_schema_extraction(
        self,
        pdf_path: str,
        company_name: str,
        fiscal_year: Optional[int],
    ) -> FinancialFieldSchema:
        """Core extraction: renders financial statement pages and asks Claude."""
        pages_b64 = self._get_financial_pages_as_images(pdf_path)
        if not pages_b64:
            log.warning("[FieldSchemaAgent] No financial pages extracted from %s", pdf_path)
            return FinancialFieldSchema()

        from config.settings import MODEL_NAME
        content: list = []

        for img_b64 in pages_b64[:8]:   # cap at 8 pages to control tokens
            content.append({
                "type":   "image",
                "source": {
                    "type":       "base64",
                    "media_type": "image/jpeg",
                    "data":       img_b64,
                },
            })

        company_hint = f" for {company_name}" if company_name else ""
        year_hint    = f" (FY{fiscal_year})" if fiscal_year else ""
        content.append({
            "type": "text",
            "text": (
                f"These pages are from the financial statements{company_hint}{year_hint}. "
                "Identify all non-standard line items using the identify_financial_fields tool."
            ),
        })

        response = self._get_client().messages.create(
            model=MODEL_NAME,
            max_tokens=1024,
            system=_SYSTEM_PROMPT,
            tools=[_SCHEMA_TOOL],
            tool_choice={"type": "tool", "name": "identify_financial_fields"},
            messages=[{"role": "user", "content": content}],
        )

        tool_input: dict = {}
        for block in response.content:
            if hasattr(block, "type") and block.type == "tool_use":
                tool_input = block.input
                break

        return self._parse_tool_response(tool_input)

    def _get_financial_pages_as_images(self, pdf_path: str) -> List[str]:
        """
        Return base64-encoded JPEG images of the financial statement pages.
        Tries TOC navigation first (zero API calls), falls back to keyword scan.
        """
        try:
            import fitz   # PyMuPDF

            doc = fitz.open(pdf_path)
            pages = self._find_pages_via_toc(doc)
            if not pages:
                pages = self._find_pages_via_keywords(doc)
            if not pages:
                # last resort: typical location for financial statements
                total = len(doc)
                start = min(40, max(0, total // 3))
                pages = list(range(start, min(start + 15, total)))

            images = []
            for page_num in pages[:8]:
                if page_num >= len(doc):
                    continue
                page = doc[page_num]
                mat  = fitz.Matrix(1.5, 1.5)     # 1.5x zoom for legibility
                pix  = page.get_pixmap(matrix=mat)
                images.append(base64.b64encode(pix.tobytes("jpeg")).decode())

            doc.close()
            return images

        except Exception as exc:
            log.warning("[FieldSchemaAgent] Page image extraction failed: %s", exc)
            return []

    @staticmethod
    def _find_pages_via_toc(doc) -> List[int]:
        """Use embedded PDF table of contents to locate financial statement pages."""
        try:
            toc = doc.get_toc()
            if not toc:
                return []

            financial_keywords = {
                "income statement", "profit and loss", "statement of profit",
                "balance sheet", "statement of financial position",
                "cash flow", "statement of cash flows",
            }
            pages: List[int] = []
            for _level, title, page_num in toc:
                if any(kw in title.lower() for kw in financial_keywords):
                    for p in range(page_num - 1, min(page_num + 5, len(doc))):
                        if p not in pages:
                            pages.append(p)
            return sorted(pages)[:12]
        except Exception:
            return []

    @staticmethod
    def _find_pages_via_keywords(doc) -> List[int]:
        """Scan page text for financial statement keywords."""
        keywords = [
            "revenue from operations", "other income", "total income",
            "cost of materials", "employee benefit expense",
            "total assets", "total liabilities", "shareholders equity",
            "cash flow from operating", "capital expenditure",
        ]
        candidates: List[tuple] = []
        for page_num in range(len(doc)):
            text = doc[page_num].get_text().lower()
            hits = sum(1 for kw in keywords if kw in text)
            if hits >= 3:
                candidates.append((page_num, hits))

        candidates.sort(key=lambda x: -x[1])
        return sorted(p for p, _ in candidates[:10])

    @staticmethod
    def _parse_tool_response(tool_input: dict) -> FinancialFieldSchema:
        """Convert Claude tool_use response into FinancialFieldSchema."""
        schema = FinancialFieldSchema()

        def _add(stmt_schema, bucket: str, items):
            for name in items:
                name = name.strip()
                if name:
                    stmt_schema.fields.append(FieldDef(name=name, extra_bucket=bucket))

        _add(schema.income_statement, "extra_cost_items",
             tool_input.get("income_statement_extra_cost_items", []))
        _add(schema.income_statement, "extra_below_ebit_items",
             tool_input.get("income_statement_below_ebit_extras", []))
        _add(schema.balance_sheet, "extra_ca_items",
             tool_input.get("balance_sheet_extra_current_assets", []))
        _add(schema.balance_sheet, "extra_nca_items",
             tool_input.get("balance_sheet_extra_non_current_assets", []))
        _add(schema.balance_sheet, "extra_cl_items",
             tool_input.get("balance_sheet_extra_current_liabilities", []))
        _add(schema.balance_sheet, "extra_ncl_items",
             tool_input.get("balance_sheet_extra_non_current_liabilities", []))
        _add(schema.cash_flow, "extra_cfo_items",
             tool_input.get("cash_flow_extra_cfo_items", []))

        return schema
