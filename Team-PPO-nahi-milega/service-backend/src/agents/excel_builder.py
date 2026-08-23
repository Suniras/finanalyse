"""
Agent 2: Excel Workbook Builder

Takes a FinancialData object and produces a professional .xlsx workbook with:
  Sheet 1  — Cover
  Sheet 2  — Income Statement  (IS)
  Sheet 3  — Balance Sheet     (BS)
  Sheet 4  — Cash Flow         (CF)
  Sheet 5  — Ratios
  Sheet 6  — Verification
  Sheet 7  — Settings
  Sheet 8  — WACC & Cost of Capital
  Sheet 9  — DCF Valuation
  Sheet 10 — DDM Valuation
  Sheet 11 — Comparable Company Analysis (Comps)

All computed cells are written as LIVE Excel formulas, not hardcoded values.
Raw extracted values are written as numbers and referenced by formulas.
"""
import threading
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

import xlsxwriter

from config.settings import (
    CORPORATE_TAX_RATE,
    DEFAULT_BETA,
    EQUITY_RISK_PREMIUM,
    EXCEL_DIR,
    RISK_FREE_RATE,
    TERMINAL_GROWTH_RATE,
)
from models.company_data import FinancialData
from models.financial_statements import BalanceSheet, CashFlowStatement, IncomeStatement
from utils.excel_styles import StyleBook
from utils.formula_registry import (
    balance_check,
    cagr,
    cash_conversion_cycle,
    closing_cash,
    col_letter,
    days_formula,
    dupont_roe,
    ebit,
    ebit_margin,
    ebitda_margin,
    effective_tax_rate,
    eps,
    free_cash_flow,
    gross_margin,
    gross_profit,
    net_change_in_cash,
    net_debt,
    net_fixed_assets,
    net_margin,
    pat,
    pbt,
    payout_ratio,
    ratio_formula,
    sum_range,
    total_assets,
    total_income,
    total_liabilities,
    total_liabilities_and_equity,
    working_capital,
    xref,
    yoy_growth,
)
from utils.logger import get_logger

log = get_logger()

# ── Sheet name constants (used for cross-references) ─────────────────────────
SH_IS  = "Income Statement"
SH_BS  = "Balance Sheet"
SH_CF  = "Cash Flow"
SH_RT  = "Ratios"
SH_VR  = "Verification"
SH_ST  = "Settings"
SH_WC  = "WACC"
SH_DCF = "DCF Valuation"
SH_DDM = "DDM Valuation"
SH_CMP = "Comps"


def _write_val(ws, row: int, col: int, value, fmt=None):
    """Write a number or None (skip None to leave cell empty)."""
    if value is None:
        return
    if fmt:
        ws.write_number(row, col, value, fmt)
    else:
        ws.write_number(row, col, value)


def _data_cols(years: List[int]) -> List[int]:
    """Return 0-based column indices for each year's data (starting at col 1 = B)."""
    return [i + 1 for i in range(len(years))]


def _hide_empty_rows(ws, row_field_map: dict, statements: list, attr_map: dict) -> None:
    """
    Hide rows (1-based) where the field is None for ALL statements.

    row_field_map  : {row_number: attr_name}  e.g. {8: 'cogs', 9: 'employee_expenses'}
    statements     : list of Pydantic model instances (IncomeStatement / BalanceSheet / CF)
    attr_map       : same mapping — we check getattr(stmt, attr_name) for each stmt
    """
    for row_1, attr in row_field_map.items():
        all_none = all(getattr(stmt, attr, None) is None for stmt in statements)
        if all_none:
            ws.set_row(row_1 - 1, None, None, {"hidden": True})


# ── Sheet: Cover ──────────────────────────────────────────────────────────────

def _build_cover(wb: xlsxwriter.Workbook, sty: StyleBook,
                 company: str, years: List[int],
                 confidence: Optional[float] = None):
    ws = wb.add_worksheet("Cover")
    ws.hide_gridlines(2)
    ws.set_column(0, 7, 14)
    ws.set_row(0, 20)
    ws.set_row(2, 50)
    ws.set_row(4, 30)
    ws.set_row(5, 20)
    ws.set_row(6, 25)

    ws.merge_range("A3:H3", company, sty.cover_title)
    ws.merge_range("A4:H4", "Financial Analysis Report", sty.cover_sub)
    ws.merge_range("A5:H5",
                   f"Fiscal Years: {' | '.join(str(y) for y in sorted(years))}",
                   sty.cover_body)

    # Extraction confidence badge
    if confidence is not None:
        conf_pct = round(confidence * 100)
        if conf_pct >= 80:
            conf_color, conf_bg = "#1e8449", "#d5f5e3"
        elif conf_pct >= 60:
            conf_color, conf_bg = "#9c6500", "#fef9c3"
        else:
            conf_color, conf_bg = "#922b21", "#fadbd8"
        conf_fmt = wb.add_format({
            "font_size": 9, "bold": True, "italic": True,
            "font_color": conf_color, "bg_color": conf_bg,
            "align": "center", "border": 1, "border_color": conf_color,
        })
        ws.merge_range("A6:H6", f"Extraction Confidence: {conf_pct}%  (AI accuracy of key figures parsed from the PDF)", conf_fmt)

    # Table of Contents
    ws.write("A8", "Contents", sty.subtitle)
    sheets = [
        (SH_IS,          "Income Statement (Profit & Loss)"),
        (SH_BS,          "Balance Sheet"),
        (SH_CF,          "Cash Flow Statement"),
        ("Common Size",  "Common Size Analysis (% of Revenue / Assets)"),
        (SH_RT,          "Financial Ratios & Analysis"),
        ("Forecasting",  "Forecasting — WMA 5-Year Projections"),
        ("Beta Regression", "Beta Regression (NIFTY 50, Blume-Adjusted)"),
        (SH_WC,          "WACC & Cost of Capital"),
        (SH_DCF,         "DCF Valuation (5-Year FCF Model)"),
        (SH_DDM,         "DDM Valuation (Dividend Discount)"),
        (SH_CMP,         "Comparable Company Analysis"),
        ("VaR & Simulation", "VaR & Monte Carlo Simulation"),
        ("DuPont Analysis",  "DuPont Analysis (3-Factor ROE)"),
        (SH_VR,          "Verification & Quality Checks"),
        (SH_ST,          "Settings & Assumptions"),
        ("Charts",       "Charts & Visualisations"),
    ]
    for i, (sheet, label) in enumerate(sheets):
        ws.write_url(f"A{9+i}", f"internal:'{sheet}'!A1", sty.cover_link, label)

    # Footer
    ts = datetime.now().strftime("%B %d, %Y %H:%M")
    ws.merge_range(f"A{16}:H{16}",
                   f"Generated by Financial Analysis AI  ·  {ts}",
                   sty.cover_footer)
    return ws


# ── Sheet: Income Statement ───────────────────────────────────────────────────

# IS, BS, CF are populated dynamically by their builder functions.
# Downstream builders (_build_ratios, _build_verification) read these globals
# AFTER the primary builders run, so the dynamic row numbers are always current.
# _WB_LOCK serialises build_workbook calls so concurrent jobs don't corrupt these globals.
IS: dict = {}
BS: dict = {}
CF: dict = {}
_WB_LOCK = threading.Lock()

# Keywords that mark a line item as exceptional / one-off
_EXCEPTIONAL_KW = frozenset([
    "exceptional", "extraordinary", "one-off", "one-time", "onetime",
    "write-off", "writeoff", "write off", "impairment", "non-recurring",
    "nonrecurring", "restructuring", "special item",
])

def _is_exceptional(label: str) -> bool:
    low = label.lower()
    return any(kw in low for kw in _EXCEPTIONAL_KW)


def _has_data(statements: list, attr: str) -> bool:
    """True if ANY statement has a non-None value for attr."""
    return any(getattr(s, attr, None) is not None for s in statements)


def _extra_keys(statements: list, extra_attr: str) -> List[str]:
    """
    Return ordered list of keys that appear in any statement's extra_* dict.
    Union across all years; first-seen order preserved.
    """
    seen: dict = {}
    for stmt in statements:
        d = getattr(stmt, extra_attr, None) or {}
        for k in d:
            if k not in seen:
                seen[k] = True
    return list(seen.keys())


def _build_is(wb: xlsxwriter.Workbook, sty: StyleBook,
              statements: List[IncomeStatement], years: List[int],
              eps_mult: int = 1):
    ws = wb.add_worksheet(SH_IS)
    ws.freeze_panes(2, 1)
    ws.hide_gridlines(2)
    ws.set_column(0, 0, 32)

    n = len(years)
    data_cols = _data_cols(years)

    for i, yr in enumerate(years):
        ws.set_column(data_cols[i], data_cols[i], 14)
        ws.write(0, data_cols[i], str(yr), sty.col_header)

    # ── Dynamic row assignment ────────────────────────────────────────────────
    # Rows are only allocated for fields that have data OR are always-shown
    # formula/subtotal rows. No spare rows - no hardcoded limits.
    _r = [1]   # mutable counter (1-based)
    _is: dict = {}
    _extra_cost_rows: dict = {}   # label -> 1-based row
    _extra_below_rows: dict = {}  # label -> 1-based row

    def _next(key: str) -> int:
        _is[key] = _r[0]; _r[0] += 1; return _is[key]

    def _blank(n: int = 1):
        _r[0] += n

    _next("header"); _blank()                   # row 1, blank row 2
    _next("revenue"); _next("other_income"); _next("total_income")
    _blank()
    _next("cost_hdr")
    if _has_data(statements, "cogs"):                _next("cogs")
    if _has_data(statements, "employee_expenses"):   _next("employee")
    if _has_data(statements, "other_operating_expenses"): _next("other_opex")
    for lbl_ in _extra_keys(statements, "extra_cost_items"):
        _extra_cost_rows[lbl_] = _r[0]; _r[0] += 1
    _next("da")                                        # always show DA row (part of total opex)
    _next("total_opex")
    _blank()
    _next("prof_hdr")
    _next("gross_profit"); _next("gross_margin")
    _next("ebitda"); _next("ebitda_margin")
    _next("ebit"); _next("ebit_margin")
    _next("interest")                                  # always show interest row
    for lbl_ in _extra_keys(statements, "extra_below_ebit_items"):
        _extra_below_rows[lbl_] = _r[0]; _r[0] += 1
    _next("pbt")
    if _has_data(statements, "tax_expense"): _next("tax")
    _next("eff_tax"); _next("pat"); _next("net_margin")
    _blank()
    _next("pershare_hdr")
    if _has_data(statements, "shares_outstanding"): _next("shares")
    _next("eps")
    if _has_data(statements, "dividends_per_share"):
        _next("dps"); _next("payout")

    # Commit to global IS (used by _build_ratios, _build_verification, etc.)
    IS.clear(); IS.update(_is)

    # ── Helper closures ───────────────────────────────────────────────────────
    def lbl(key: str, text: str, fmt=None):
        ws.write(IS[key] - 1, 0, text, fmt or sty.line_label)

    def val(key: str, col_idx: int, value, fmt=None):
        if key in IS:
            _write_val(ws, IS[key] - 1, col_idx, value, fmt or sty.num)

    def fml(key: str, col_idx: int, formula: str, fmt=None, value: float = 0.0):
        if key in IS:
            ws.write_formula(IS[key] - 1, col_idx, formula, fmt or sty.num, value)

    def cx(col_idx: int) -> str:
        return col_letter(col_idx + 1)

    # ── Labels ────────────────────────────────────────────────────────────────
    ws.write(IS["header"] - 1, 0, "INCOME STATEMENT", sty.col_header)
    lbl("revenue",       "Net Revenue / Net Sales")
    lbl("other_income",  "Other Income")
    lbl("total_income",  "Total Income",                    sty.subtotal_label)
    lbl("cost_hdr",      "COST STRUCTURE",                  sty.section_label)
    if "cogs"       in IS: lbl("cogs",      "Cost of Revenue / COGS")
    if "employee"   in IS: lbl("employee",  "Employee Expenses")
    if "other_opex" in IS: lbl("other_opex","Other Operating Expenses")
    for lbl_, row in _extra_cost_rows.items():
        ws.write(row - 1, 0, lbl_, sty.exceptional_label if _is_exceptional(lbl_) else sty.line_label)
    lbl("da",            "Depreciation & Amortisation")     # always shown in cost structure
    lbl("total_opex",    "Total Operating Expenses",        sty.subtotal_label)
    lbl("prof_hdr",      "PROFITABILITY",                   sty.section_label)
    lbl("gross_profit",  "Gross Profit",                    sty.subtotal_label)
    lbl("gross_margin",  "  Gross Margin %")
    lbl("ebitda",        "EBITDA",                          sty.subtotal_label)
    lbl("ebitda_margin", "  EBITDA Margin %")
    lbl("ebit",          "EBIT (Operating Profit)",         sty.subtotal_label)
    lbl("ebit_margin",   "  EBIT Margin %")
    lbl("interest",      "Interest / Finance Costs")        # always shown
    for lbl_, row in _extra_below_rows.items():
        ws.write(row - 1, 0, lbl_, sty.exceptional_label if _is_exceptional(lbl_) else sty.line_label)
    lbl("pbt",           "Profit Before Tax (PBT)",         sty.subtotal_label)
    if "tax"      in IS: lbl("tax",      "Tax Expense")
    lbl("eff_tax",       "  Effective Tax Rate %")
    lbl("pat",           "NET PROFIT (PAT)",                sty.subtotal_label)
    lbl("net_margin",    "  Net Margin %")
    lbl("pershare_hdr",  "PER SHARE DATA",                  sty.section_label)
    if "shares"   in IS: lbl("shares",   "Shares Outstanding (Mn)")
    lbl("eps",           "EPS (Basic)",                     sty.subtotal_label)
    if "dps"      in IS: lbl("dps",      "Dividends Per Share")
    if "payout"   in IS: lbl("payout",   "  Payout Ratio %")

    # ── YoY and CAGR column headers ───────────────────────────────────────────
    yoy_start = data_cols[-1] + 1
    for i in range(n - 1):
        c = yoy_start + i
        ws.set_column(c, c, 12)
        if i + 1 < n:
            ws.write(0, c, f"YoY {years[i]}→{years[i+1]}", sty.col_header_gold)
    cagr_col = yoy_start + max(n - 1, 0)
    if n > 1:
        ws.set_column(cagr_col, cagr_col, 12)
        ws.write(0, cagr_col, f"CAGR {years[0]}→{years[-1]}", sty.col_header_gold)

    # ── Values and Formulas per year ─────────────────────────────────────────
    _col_vals: list = []   # list of {row -> float} for YoY/CAGR caching

    for i, (yr, stmt) in enumerate(zip(years, statements)):
        c   = data_cols[i]
        _cx = cx(c)

        _rev    = stmt.revenue or 0.0
        _oi     = stmt.other_income or 0.0
        _cogs   = stmt.cogs or 0.0
        _emp    = stmt.employee_expenses or 0.0
        _opex   = stmt.other_operating_expenses or 0.0
        _extra_c_sum = sum((stmt.extra_cost_items or {}).values())
        _da     = stmt.depreciation_amortization or 0.0
        _int    = stmt.interest_expense or 0.0
        _extra_b_sum = sum((stmt.extra_below_ebit_items or {}).values())
        _tax    = stmt.tax_expense or 0.0
        _shares = stmt.shares_outstanding or 0.0
        _dps_v  = stmt.dividends_per_share or 0.0
        _pbt    = stmt.pbt or 0.0
        _pat    = stmt.pat or 0.0

        _ti      = _rev + _oi
        _opex_t  = _cogs + _emp + _opex + _da + _extra_c_sum  # includes DA (matches reported Total Expenses)
        _gp      = _rev - _cogs
        _ebitda  = stmt.ebitda if stmt.ebitda is not None else (_pbt + _int + _da)
        _ebit_v  = _ebitda - _da
        _gm      = (_gp / _rev)     if _rev  else 0.0
        _ebitdam = (_ebitda / _rev) if _rev  else 0.0
        _ebitm   = (_ebit_v / _rev) if _rev  else 0.0
        _etx     = (_tax / _pbt)    if _pbt  else 0.0
        _nm      = (_pat / _rev)    if _rev  else 0.0
        _eps_v   = (_pat / _shares * eps_mult) if _shares else 0.0
        _pout    = (_dps_v / _eps_v) if _eps_v else 0.0

        _col_vals.append({
            IS["revenue"]: _rev,
            IS["ebitda"]:  _ebitda,
            IS["ebit"]:    _ebit_v,
            IS["pat"]:     _pat,
        })

        # Raw extracted values
        val("revenue",       c, stmt.revenue)
        val("other_income",  c, stmt.other_income)
        val("cogs",          c, stmt.cogs)
        val("employee",      c, stmt.employee_expenses)
        val("other_opex",    c, stmt.other_operating_expenses)
        val("da",            c, stmt.depreciation_amortization)
        val("interest",      c, stmt.interest_expense)
        val("tax",           c, stmt.tax_expense)
        val("shares",        c, stmt.shares_outstanding, sty.num_int)
        val("dps",           c, stmt.dividends_per_share)

        # Extra cost items (all - no limit); exceptional items get yellow highlight
        for lbl_, row in _extra_cost_rows.items():
            _fmt = sty.exceptional_num if _is_exceptional(lbl_) else sty.num
            _write_val(ws, row - 1, c, (stmt.extra_cost_items or {}).get(lbl_), _fmt)

        # Extra below-EBIT items (all - no limit); exceptional items get yellow highlight
        for lbl_, row in _extra_below_rows.items():
            _fmt = sty.exceptional_num if _is_exceptional(lbl_) else sty.num
            _write_val(ws, row - 1, c, (stmt.extra_below_ebit_items or {}).get(lbl_), _fmt)

        # EBITDA - extracted or fallback formula
        if stmt.ebitda is not None:
            val("ebitda", c, stmt.ebitda, sty.num_sub)
        else:
            _pbt_ref = f"{_cx}{IS['pbt']}"
            _int_ref = f"{_cx}{IS['interest']}" if "interest" in IS else "0"
            _da_ref  = f"{_cx}{IS['da']}"       if "da"       in IS else "0"
            fml("ebitda", c,
                f"=IFERROR({_pbt_ref}+{_int_ref}+{_da_ref},\"\")",
                sty.num_sub, _ebitda)

        if stmt.pat is not None:
            val("pat", c, stmt.pat, sty.num_sub)
        if stmt.pbt is not None:
            val("pbt", c, stmt.pbt, sty.num_sub)

        # Computed formulas (sum all rows in each cost section dynamically)
        _cost_start = IS["cost_hdr"] + 1
        fml("total_income", c, total_income(_cx, IS["revenue"], IS["other_income"]), sty.num_sub, _ti)
        fml("total_opex",   c, f"=SUM({_cx}{_cost_start}:{_cx}{IS['total_opex'] - 1})", sty.num_sub, _opex_t)

        # Gross profit: revenue - cogs if cogs exists
        # For no-COGS (IT/service) companies: revenue minus non-DA opex (exclude DA to keep GP meaningful)
        _non_da_opex = _cogs + _emp + _opex + _extra_c_sum
        if "cogs" in IS:
            fml("gross_profit", c, gross_profit(IS["revenue"], IS["cogs"], _cx), sty.num_sub, _gp)
        elif "da" in IS:
            fml("gross_profit", c,
                f"=IFERROR({_cx}{IS['revenue']}-({_cx}{IS['total_opex']}-{_cx}{IS['da']}),\"\")",
                sty.num_sub, _rev - _non_da_opex)
        else:
            fml("gross_profit", c,
                f"=IFERROR({_cx}{IS['revenue']}-{_cx}{IS['total_opex']},\"\")",
                sty.num_sub, _rev - _non_da_opex)

        _gm = (_rev - _non_da_opex) / _rev if _rev else 0.0   # recalculate gross margin correctly
        fml("gross_margin",  c, gross_margin(IS["gross_profit"], IS["revenue"], _cx), sty.pct, _gm)
        fml("ebitda_margin", c, ebitda_margin(IS["ebitda"], IS["revenue"], _cx), sty.pct, _ebitdam)

        # EBIT = EBITDA - DA (DA is now in cost structure, EBITDA formula still uses PBT+Int+DA)
        fml("ebit", c, ebit(IS["ebitda"], IS["da"], _cx), sty.num_sub, _ebit_v)

        fml("ebit_margin", c, ebit_margin(IS["ebit"], IS["revenue"], _cx), sty.pct, _ebitm)

        if "tax" in IS and "pbt" in IS:
            fml("eff_tax", c, effective_tax_rate(IS["tax"], IS["pbt"], _cx), sty.pct, _etx)
        else:
            val("eff_tax", c, _etx or None, sty.pct)

        fml("net_margin", c, net_margin(IS["pat"], IS["revenue"], _cx), sty.pct, _nm)

        if "shares" in IS:
            fml("eps", c, eps(IS["pat"], IS["shares"], _cx, eps_mult), sty.num_sub, _eps_v)
        else:
            val("eps", c, _eps_v, sty.num_sub)

        if "dps" in IS and "eps" in IS:
            fml("payout", c, payout_ratio(IS["dps"], IS["eps"], _cx), sty.pct, _pout)

    # ── YoY Growth Columns ────────────────────────────────────────────────────
    growth_rows = [r for r in [IS.get("revenue"), IS.get("ebitda"), IS.get("ebit"), IS.get("pat")] if r]
    for i in range(n - 1):
        yc = yoy_start + i
        prev_cx = cx(data_cols[i])
        curr_cx = cx(data_cols[i + 1])
        for row in growth_rows:
            prev_v = _col_vals[i].get(row, 0.0)
            curr_v = _col_vals[i + 1].get(row, 0.0)
            yoy_v  = (curr_v - prev_v) / abs(prev_v) if prev_v else 0.0
            ws.write_formula(row - 1, yc, yoy_growth(curr_cx, prev_cx, row),
                             sty.pct_growth_pos, yoy_v)

    # ── CAGR Column ───────────────────────────────────────────────────────────
    if n > 1:
        s_cx = cx(data_cols[0])
        e_cx = cx(data_cols[-1])
        periods = n - 1
        for row in growth_rows:
            s_v = _col_vals[0].get(row, 0.0)
            e_v = _col_vals[-1].get(row, 0.0)
            cagr_v = (e_v / s_v) ** (1.0 / periods) - 1.0 if s_v and s_v > 0 else 0.0
            ws.write_formula(row - 1, cagr_col, cagr(e_cx, s_cx, row, periods),
                             sty.pct_growth_pos, cagr_v)

    # ── Source Citations Column ────────────────────────────────────────────────
    _merged_cit: dict = {}
    for _s in statements:
        if _s.citations:
            _merged_cit.update(_s.citations)
    if _merged_cit:
        _src_col = cagr_col + 1
        ws.set_column(_src_col, _src_col, 7)
        ws.write(0, _src_col, "Src", sty.cite_header)
        for _field, _row in IS.items():
            _cit = _merged_cit.get(_field)
            if _cit:
                ws.write(_row - 1, _src_col, _cit, sty.cite)

    return ws


# ── Sheet: Balance Sheet ──────────────────────────────────────────────────────


def _build_bs(wb: xlsxwriter.Workbook, sty: StyleBook,
              statements: List[BalanceSheet], years: List[int]):
    ws = wb.add_worksheet(SH_BS)
    ws.freeze_panes(2, 1)
    ws.hide_gridlines(2)
    ws.set_column(0, 0, 32)

    data_cols = _data_cols(years)
    for i, yr in enumerate(years):
        ws.set_column(data_cols[i], data_cols[i], 14)
        ws.write(0, data_cols[i], str(yr), sty.col_header)

    # ── Dynamic row assignment ────────────────────────────────────────────────
    _r = [1]
    _bs: dict = {}
    _extra_ca_rows:  dict = {}
    _extra_nca_rows: dict = {}
    _extra_cl_rows:  dict = {}
    _extra_ncl_rows: dict = {}

    def _next(key: str) -> int:
        _bs[key] = _r[0]; _r[0] += 1; return _bs[key]

    def _blank(n_: int = 1):
        _r[0] += n_

    _next("header"); _blank()

    # Current Assets
    _next("ca_hdr")
    if _has_data(statements, "cash_and_equivalents"):    _next("cash")
    if _has_data(statements, "short_term_investments"):  _next("sti")
    if _has_data(statements, "accounts_receivable"):     _next("receivables")
    if _has_data(statements, "inventory"):               _next("inventory")
    if _has_data(statements, "other_current_assets"):    _next("other_ca")
    for lbl_ in _extra_keys(statements, "extra_ca_items"):
        _extra_ca_rows[lbl_] = _r[0]; _r[0] += 1
    _next("total_ca")
    _blank()

    # Non-Current Assets
    _next("nca_hdr")
    _has_gross = _has_data(statements, "gross_fixed_assets")
    if _has_gross:
        _next("gross_fa"); _next("acc_dep")
    _next("net_fa")
    if _has_data(statements, "capital_wip"):               _next("cwip")
    if _has_data(statements, "intangible_assets"):         _next("intangibles")
    if _has_data(statements, "goodwill"):                  _next("goodwill")
    if _has_data(statements, "long_term_investments"):     _next("lt_invest")
    if _has_data(statements, "right_of_use_assets"):       _next("rou_assets")
    if _has_data(statements, "deferred_tax_assets"):       _next("deferred_tax_a")
    if _has_data(statements, "other_non_current_assets"):  _next("other_nca")
    for lbl_ in _extra_keys(statements, "extra_nca_items"):
        _extra_nca_rows[lbl_] = _r[0]; _r[0] += 1
    _next("total_nca")
    _next("total_assets")
    _blank()

    # Current Liabilities
    _next("cl_hdr")
    if _has_data(statements, "short_term_borrowings"):      _next("st_borr")
    if _has_data(statements, "accounts_payable"):           _next("payables")
    if _has_data(statements, "other_current_liabilities"):  _next("other_cl")
    for lbl_ in _extra_keys(statements, "extra_cl_items"):
        _extra_cl_rows[lbl_] = _r[0]; _r[0] += 1
    _next("total_cl")
    _blank()

    # Non-Current Liabilities
    _next("ncl_hdr")
    if _has_data(statements, "long_term_debt"):                 _next("lt_debt")
    if _has_data(statements, "deferred_tax_liabilities"):       _next("dt_liab")
    if _has_data(statements, "other_non_current_liabilities"):  _next("other_ncl")
    for lbl_ in _extra_keys(statements, "extra_ncl_items"):
        _extra_ncl_rows[lbl_] = _r[0]; _r[0] += 1
    _next("total_ncl")
    _next("total_liab")
    _blank()

    # Equity
    _next("eq_hdr")
    if _has_data(statements, "share_capital"):        _next("share_cap")
    if _has_data(statements, "reserves_and_surplus"): _next("reserves")
    if _has_data(statements, "minority_interest"):    _next("mi")
    _next("total_equity")
    _next("total_le")
    _blank()

    # Summary
    _next("balance_check")
    _next("wc")
    _next("net_debt")

    # Commit to global BS (used by _build_ratios, _build_verification, _build_cf, etc.)
    BS.clear(); BS.update(_bs)

    # ── Helper closures ───────────────────────────────────────────────────────
    def lbl(key: str, text: str, fmt=None):
        ws.write(BS[key] - 1, 0, text, fmt or sty.line_label)

    def val(key: str, col_idx: int, value, fmt=None):
        if key in BS:
            _write_val(ws, BS[key] - 1, col_idx, value, fmt or sty.num)

    def fml(key: str, col_idx: int, formula: str, fmt=None, value: float = 0):
        if key in BS:
            ws.write_formula(BS[key] - 1, col_idx, formula, fmt or sty.num, value)

    def cx(col_idx: int) -> str:
        return col_letter(col_idx + 1)

    ws.write(BS["header"] - 1, 0, "BALANCE SHEET", sty.col_header)

    # ── Labels ────────────────────────────────────────────────────────────────
    lbl("ca_hdr",     "CURRENT ASSETS",                    sty.section_label)
    if "cash"         in BS: lbl("cash",          "Cash & Cash Equivalents")
    if "sti"          in BS: lbl("sti",           "Short-Term Investments")
    if "receivables"  in BS: lbl("receivables",   "Trade Receivables / Debtors")
    if "inventory"    in BS: lbl("inventory",     "Inventories")
    if "other_ca"     in BS: lbl("other_ca",      "Other Current Assets")
    for lbl_, row in _extra_ca_rows.items():
        ws.write(row - 1, 0, lbl_, sty.line_label)
    lbl("total_ca",   "TOTAL CURRENT ASSETS",              sty.subtotal_label)

    lbl("nca_hdr",    "NON-CURRENT ASSETS",                sty.section_label)
    if "gross_fa"     in BS: lbl("gross_fa",      "Gross Fixed Assets (Gross Block)")
    if "acc_dep"      in BS: lbl("acc_dep",       "Less: Accumulated Depreciation")
    lbl("net_fa",              "Net Fixed Assets (Net Block)",  sty.subtotal_label)
    if "cwip"         in BS: lbl("cwip",          "Capital Work-in-Progress")
    if "intangibles"  in BS: lbl("intangibles",   "Intangible Assets")
    if "goodwill"     in BS: lbl("goodwill",      "Goodwill")
    if "lt_invest"    in BS: lbl("lt_invest",     "Long-Term Investments")
    if "rou_assets"   in BS: lbl("rou_assets",    "Right-of-Use Assets (Ind AS 116)")
    if "deferred_tax_a" in BS: lbl("deferred_tax_a", "Deferred Tax Assets (Net)")
    if "other_nca"    in BS: lbl("other_nca",     "Other Non-Current Assets")
    for lbl_, row in _extra_nca_rows.items():
        ws.write(row - 1, 0, lbl_, sty.line_label)
    lbl("total_nca",  "TOTAL NON-CURRENT ASSETS",          sty.subtotal_label)
    lbl("total_assets","TOTAL ASSETS",                      sty.subtotal_label)

    lbl("cl_hdr",     "CURRENT LIABILITIES",               sty.section_label)
    if "st_borr"      in BS: lbl("st_borr",    "Short-Term Borrowings")
    if "payables"     in BS: lbl("payables",   "Trade Payables / Creditors")
    if "other_cl"     in BS: lbl("other_cl",   "Other Current Liabilities")
    for lbl_, row in _extra_cl_rows.items():
        ws.write(row - 1, 0, lbl_, sty.line_label)
    lbl("total_cl",   "TOTAL CURRENT LIABILITIES",         sty.subtotal_label)

    lbl("ncl_hdr",    "NON-CURRENT LIABILITIES",           sty.section_label)
    if "lt_debt"      in BS: lbl("lt_debt",    "Long-Term Debt / Borrowings")
    if "dt_liab"      in BS: lbl("dt_liab",    "Deferred Tax Liabilities")
    if "other_ncl"    in BS: lbl("other_ncl",  "Other Non-Current Liabilities")
    for lbl_, row in _extra_ncl_rows.items():
        ws.write(row - 1, 0, lbl_, sty.line_label)
    lbl("total_ncl",  "TOTAL NON-CURRENT LIABILITIES",     sty.subtotal_label)
    lbl("total_liab", "TOTAL LIABILITIES",                  sty.subtotal_label)

    lbl("eq_hdr",     "SHAREHOLDERS' EQUITY",              sty.section_label)
    if "share_cap"    in BS: lbl("share_cap", "Share Capital (Paid-up)")
    if "reserves"     in BS: lbl("reserves",  "Reserves & Surplus")
    if "mi"           in BS: lbl("mi",        "Minority / Non-Controlling Interest")
    lbl("total_equity","TOTAL EQUITY",                      sty.subtotal_label)
    lbl("total_le",   "TOTAL LIABILITIES + EQUITY",         sty.subtotal_label)

    lbl("balance_check", "Balance Sheet Check",             sty.section_label)
    lbl("wc",            "Working Capital")
    lbl("net_debt",      "Net Debt")

    # ── Values and Formulas per year ──────────────────────────────────────────
    for i, (yr, stmt) in enumerate(zip(years, statements)):
        c   = data_cols[i]
        _cx = cx(c)

        # Pre-compute derived values
        _cash_v    = stmt.cash_and_equivalents or 0.0
        _sti_v     = stmt.short_term_investments or 0.0
        _recv      = stmt.accounts_receivable or 0.0
        _inv_v     = stmt.inventory or 0.0
        _other_ca  = stmt.other_current_assets or 0.0
        _gfa       = stmt.gross_fixed_assets or 0.0
        _adep      = stmt.accumulated_depreciation or 0.0
        _nfa       = (stmt.net_fixed_assets if stmt.net_fixed_assets is not None
                      else _gfa - _adep)
        _cwip_v    = stmt.capital_wip or 0.0
        _intang    = stmt.intangible_assets or 0.0
        _gw        = stmt.goodwill or 0.0
        _lt_inv    = stmt.long_term_investments or 0.0
        _rou       = stmt.right_of_use_assets or 0.0
        _dta       = stmt.deferred_tax_assets or 0.0
        _other_nca = stmt.other_non_current_assets or 0.0
        _stb       = stmt.short_term_borrowings or 0.0
        _pay       = stmt.accounts_payable or 0.0
        _other_cl  = stmt.other_current_liabilities or 0.0
        _ltd       = stmt.long_term_debt or 0.0
        _dtl       = stmt.deferred_tax_liabilities or 0.0
        _other_ncl = stmt.other_non_current_liabilities or 0.0
        _sc        = stmt.share_capital or 0.0
        _res       = stmt.reserves_and_surplus or 0.0
        _mi_v      = stmt.minority_interest or 0.0

        _extra_ca_vals  = list((stmt.extra_ca_items  or {}).values())
        _extra_nca_vals = list((stmt.extra_nca_items or {}).values())
        _extra_cl_vals  = list((stmt.extra_cl_items  or {}).values())
        _extra_ncl_vals = list((stmt.extra_ncl_items or {}).values())

        _total_ca    = _cash_v + _sti_v + _recv + _inv_v + _other_ca + sum(_extra_ca_vals)
        _total_nca   = (_nfa + _cwip_v + _intang + _gw + _lt_inv
                        + _rou + _dta + _other_nca + sum(_extra_nca_vals))
        _total_assets = _total_ca + _total_nca
        _total_cl    = _stb + _pay + _other_cl + sum(_extra_cl_vals)
        _total_ncl   = _ltd + _dtl + _other_ncl + sum(_extra_ncl_vals)
        _total_liab  = _total_cl + _total_ncl
        _total_eq    = _sc + _res + _mi_v
        _total_le    = _total_liab + _total_eq
        _wc_v        = _total_ca - _total_cl
        _net_debt_v  = _ltd + _stb - _cash_v - _sti_v

        # Raw extracted values
        val("cash",          c, stmt.cash_and_equivalents)
        val("sti",           c, stmt.short_term_investments)
        val("receivables",   c, stmt.accounts_receivable)
        val("inventory",     c, stmt.inventory)
        val("other_ca",      c, stmt.other_current_assets)
        for lbl_, row in _extra_ca_rows.items():
            _write_val(ws, row - 1, c, (stmt.extra_ca_items or {}).get(lbl_), sty.num)

        val("gross_fa",      c, stmt.gross_fixed_assets)
        val("acc_dep",       c, stmt.accumulated_depreciation)
        val("cwip",          c, stmt.capital_wip)
        val("intangibles",   c, stmt.intangible_assets)
        val("goodwill",      c, stmt.goodwill)
        val("lt_invest",     c, stmt.long_term_investments)
        val("rou_assets",    c, stmt.right_of_use_assets)
        val("deferred_tax_a", c, stmt.deferred_tax_assets)
        val("other_nca",     c, stmt.other_non_current_assets)
        for lbl_, row in _extra_nca_rows.items():
            _write_val(ws, row - 1, c, (stmt.extra_nca_items or {}).get(lbl_), sty.num)

        val("st_borr",   c, stmt.short_term_borrowings)
        val("payables",  c, stmt.accounts_payable)
        val("other_cl",  c, stmt.other_current_liabilities)
        for lbl_, row in _extra_cl_rows.items():
            _write_val(ws, row - 1, c, (stmt.extra_cl_items or {}).get(lbl_), sty.num)

        val("lt_debt",   c, stmt.long_term_debt)
        val("dt_liab",   c, stmt.deferred_tax_liabilities)
        val("other_ncl", c, stmt.other_non_current_liabilities)
        for lbl_, row in _extra_ncl_rows.items():
            _write_val(ws, row - 1, c, (stmt.extra_ncl_items or {}).get(lbl_), sty.num)

        val("share_cap", c, stmt.share_capital)
        val("reserves",  c, stmt.reserves_and_surplus)
        val("mi",        c, stmt.minority_interest)

        # Formulas - dynamic SUM covering the full section (header+1 to total-1)
        _ca_start  = BS["ca_hdr"]  + 1
        _nca_start = BS["nca_hdr"] + 1
        _cl_start  = BS["cl_hdr"]  + 1
        _ncl_start = BS["ncl_hdr"] + 1
        _eq_start  = BS["eq_hdr"]  + 1

        fml("total_ca", c,
            f"=SUM({_cx}{_ca_start}:{_cx}{BS['total_ca'] - 1})", sty.num_sub, _total_ca)

        if "gross_fa" in BS and stmt.gross_fixed_assets is not None:
            # Report provides gross block + accumulated dep: use formula
            fml("net_fa", c,
                net_fixed_assets(BS["gross_fa"], BS["acc_dep"], _cx), sty.num_sub, _nfa)
        elif _nfa:
            # Report only discloses net PPE (no gross block breakdown): write directly
            val("net_fa", c, _nfa, sty.num_sub)
        else:
            val("net_fa", c, None, sty.num_sub)

        # NCA total: sum from net_fa to total_nca-1 (gross_fa/acc_dep excluded as they
        # sit above net_fa and net_fa is their subtotal)
        fml("total_nca", c,
            f"=SUM({_cx}{BS['net_fa']}:{_cx}{BS['total_nca'] - 1})", sty.num_sub, _total_nca)
        fml("total_assets", c,
            total_assets(BS["total_ca"], BS["total_nca"], _cx), sty.num_sub, _total_assets)

        fml("total_cl", c,
            f"=SUM({_cx}{_cl_start}:{_cx}{BS['total_cl'] - 1})", sty.num_sub, _total_cl)
        fml("total_ncl", c,
            f"=SUM({_cx}{_ncl_start}:{_cx}{BS['total_ncl'] - 1})", sty.num_sub, _total_ncl)
        fml("total_liab", c,
            total_liabilities(BS["total_cl"], BS["total_ncl"], _cx), sty.num_sub, _total_liab)
        fml("total_equity", c,
            f"=SUM({_cx}{_eq_start}:{_cx}{BS['total_equity'] - 1})", sty.num_sub, _total_eq)
        fml("total_le", c,
            total_liabilities_and_equity(BS["total_liab"], BS["total_equity"], _cx),
            sty.num_sub, _total_le)

        bc     = balance_check(BS["total_assets"], BS["total_le"], _cx)
        bc_val = ("BALANCED" if abs(_total_assets - _total_le) < 1
                  else f"ERROR: Diff = {_total_assets - _total_le:.2f}")
        ws.write_formula(BS["balance_check"] - 1, c, bc, sty.pass_fmt, bc_val)

        fml("wc", c, working_capital(BS["total_ca"], BS["total_cl"], _cx), value=_wc_v)
        if "lt_debt" in BS and "st_borr" in BS and "cash" in BS and "sti" in BS:
            fml("net_debt", c,
                net_debt(BS["lt_debt"], BS["st_borr"], BS["cash"], BS["sti"], _cx),
                value=_net_debt_v)
        else:
            _write_val(ws, BS["net_debt"] - 1, c, _net_debt_v)

    # ── Source Citations Column ────────────────────────────────────────────────
    _merged_cit_bs: dict = {}
    for _s in statements:
        if _s.citations:
            _merged_cit_bs.update(_s.citations)
    if _merged_cit_bs:
        _src_col = data_cols[-1] + 1
        ws.set_column(_src_col, _src_col, 7)
        ws.write(0, _src_col, "Src", sty.cite_header)
        for _field, _row in BS.items():
            _cit = _merged_cit_bs.get(_field)
            if _cit:
                ws.write(_row - 1, _src_col, _cit, sty.cite)

    return ws


# ── Sheet: Cash Flow ──────────────────────────────────────────────────────────


def _build_cf(wb: xlsxwriter.Workbook, sty: StyleBook,
              statements: List[CashFlowStatement], years: List[int]):
    ws = wb.add_worksheet(SH_CF)
    ws.freeze_panes(2, 1)
    ws.hide_gridlines(2)
    ws.set_column(0, 0, 32)

    data_cols = _data_cols(years)
    for i, yr in enumerate(years):
        ws.set_column(data_cols[i], data_cols[i], 14)
        ws.write(0, data_cols[i], str(yr), sty.col_header)

    # ── Dynamic row assignment ────────────────────────────────────────────────
    _r = [1]
    _cf: dict = {}
    _extra_cfo_rows: dict = {}

    def _next(key: str) -> int:
        _cf[key] = _r[0]; _r[0] += 1; return _cf[key]

    def _blank(n_: int = 1):
        _r[0] += n_

    _next("header"); _blank()

    # Operating Activities
    _next("ops_hdr")
    if _has_data(statements, "net_income"):                    _next("net_income")
    if _has_data(statements, "depreciation_amortization"):     _next("da")
    if _has_data(statements, "changes_in_working_capital"):    _next("wc_chg")
    if _has_data(statements, "other_operating_adjustments"):   _next("other_ops")
    for lbl_ in _extra_keys(statements, "extra_cfo_items"):
        _extra_cfo_rows[lbl_] = _r[0]; _r[0] += 1
    _next("cfo")
    _blank()

    # Investing Activities
    _next("inv_hdr")
    if _has_data(statements, "capex"):                         _next("capex")
    if _has_data(statements, "proceeds_from_asset_sales"):     _next("asset_sale")
    if _has_data(statements, "acquisitions"):                  _next("acquisit")
    if _has_data(statements, "investments_net"):               _next("invest_net")
    _next("cfi")
    _blank()

    # Financing Activities
    _next("fin_hdr")
    if _has_data(statements, "debt_raised"):    _next("debt_raised")
    if _has_data(statements, "debt_repaid"):    _next("debt_repaid")
    if _has_data(statements, "dividends_paid"): _next("dividends")
    if _has_data(statements, "share_issuance"): _next("sh_issue")
    if _has_data(statements, "share_buyback"):  _next("buyback")
    _next("cff")
    _blank()

    # Summary
    _next("sum_hdr")
    _next("net_change")
    if _has_data(statements, "opening_cash"): _next("open_cash")
    _next("close_cash")
    _next("fcf")
    _blank()
    _next("cf_check")

    # Commit to global CF
    CF.clear(); CF.update(_cf)

    # ── Helper closures ───────────────────────────────────────────────────────
    def lbl(key: str, text: str, fmt=None):
        ws.write(CF[key] - 1, 0, text, fmt or sty.line_label)

    def val(key: str, col_idx: int, value, fmt=None):
        if key in CF:
            _write_val(ws, CF[key] - 1, col_idx, value, fmt or sty.num)

    def fml(key: str, col_idx: int, formula: str, fmt=None, value: float = 0):
        if key in CF:
            ws.write_formula(CF[key] - 1, col_idx, formula, fmt or sty.num, value)

    def cx(col_idx: int) -> str:
        return col_letter(col_idx + 1)

    # ── Labels ────────────────────────────────────────────────────────────────
    ws.write(CF["header"] - 1, 0, "CASH FLOW STATEMENT", sty.col_header)

    lbl("ops_hdr",    "OPERATING ACTIVITIES",              sty.section_label)
    if "net_income" in CF: lbl("net_income", "Net Income / PAT")
    if "da"         in CF: lbl("da",         "Add: Depreciation & Amortisation")
    if "wc_chg"     in CF: lbl("wc_chg",     "Changes in Working Capital")
    if "other_ops"  in CF: lbl("other_ops",  "Other Operating Adjustments")
    for lbl_, row in _extra_cfo_rows.items():
        ws.write(row - 1, 0, lbl_, sty.line_label)
    lbl("cfo",        "CASH FROM OPERATIONS (CFO)",        sty.subtotal_label)

    lbl("inv_hdr",    "INVESTING ACTIVITIES",              sty.section_label)
    if "capex"      in CF: lbl("capex",      "Capital Expenditure (Capex)")
    if "asset_sale" in CF: lbl("asset_sale", "Proceeds from Asset Sales")
    if "acquisit"   in CF: lbl("acquisit",   "Acquisitions")
    if "invest_net" in CF: lbl("invest_net", "Net Investments")
    lbl("cfi",        "CASH FROM INVESTING (CFI)",         sty.subtotal_label)

    lbl("fin_hdr",    "FINANCING ACTIVITIES",              sty.section_label)
    if "debt_raised" in CF: lbl("debt_raised", "Debt Raised")
    if "debt_repaid" in CF: lbl("debt_repaid", "Debt Repaid")
    if "dividends"   in CF: lbl("dividends",   "Dividends Paid")
    if "sh_issue"    in CF: lbl("sh_issue",    "Share Issuance")
    if "buyback"     in CF: lbl("buyback",     "Share Buyback")
    lbl("cff",        "CASH FROM FINANCING (CFF)",         sty.subtotal_label)

    lbl("sum_hdr",    "SUMMARY",                           sty.section_label)
    lbl("net_change", "Net Change in Cash",                sty.subtotal_label)
    if "open_cash" in CF: lbl("open_cash",  "Opening Cash Balance")
    lbl("close_cash", "Closing Cash Balance",              sty.subtotal_label)
    lbl("fcf",        "FREE CASH FLOW (FCF)",              sty.subtotal_label)
    lbl("cf_check",   "CF Reconciliation Check",           sty.section_label)

    # ── Values and Formulas per year ──────────────────────────────────────────
    for i, (yr, stmt) in enumerate(zip(years, statements)):
        c   = data_cols[i]
        _cx = cx(c)

        # Pre-compute derived values
        _ni       = stmt.net_income or 0.0
        _da_cf    = stmt.depreciation_amortization or 0.0
        _wc_chg   = stmt.changes_in_working_capital or 0.0
        _oth_ops  = stmt.other_operating_adjustments or 0.0
        _capex    = stmt.capex or 0.0
        _asale    = stmt.proceeds_from_asset_sales or 0.0
        _acq      = stmt.acquisitions or 0.0
        _inv_net  = stmt.investments_net or 0.0
        _d_raised = stmt.debt_raised or 0.0
        _d_repaid = stmt.debt_repaid or 0.0
        _divs     = stmt.dividends_paid or 0.0
        _sh_iss   = stmt.share_issuance or 0.0
        _buyback  = stmt.share_buyback or 0.0
        _open     = stmt.opening_cash or 0.0

        _extra_cfo_vals = list((stmt.extra_cfo_items or {}).values())
        _cfo = (stmt.cash_from_operations if stmt.cash_from_operations is not None
                else _ni + _da_cf + _wc_chg + _oth_ops + sum(_extra_cfo_vals))
        _cfi = (stmt.cash_from_investing if stmt.cash_from_investing is not None
                else _capex + _asale + _acq + _inv_net)
        _cff = (stmt.cash_from_financing if stmt.cash_from_financing is not None
                else _d_raised + _d_repaid + _divs + _sh_iss + _buyback)
        _net_chg = _cfo + _cfi + _cff
        _close   = _open + _net_chg
        _fcf     = _cfo + _capex  # capex is typically negative

        val("net_income", c, stmt.net_income)
        val("da",         c, stmt.depreciation_amortization)
        val("wc_chg",     c, stmt.changes_in_working_capital)
        val("other_ops",  c, stmt.other_operating_adjustments)
        for lbl_, row in _extra_cfo_rows.items():
            _write_val(ws, row - 1, c, (stmt.extra_cfo_items or {}).get(lbl_), sty.num)

        _ops_start = CF["ops_hdr"] + 1
        if stmt.cash_from_operations is not None:
            val("cfo", c, stmt.cash_from_operations, sty.num_sub)
        else:
            fml("cfo", c,
                f"=SUM({_cx}{_ops_start}:{_cx}{CF['cfo'] - 1})", sty.num_sub, _cfo)

        val("capex",      c, stmt.capex)
        val("asset_sale", c, stmt.proceeds_from_asset_sales)
        val("acquisit",   c, stmt.acquisitions)
        val("invest_net", c, stmt.investments_net)
        _inv_start = CF["inv_hdr"] + 1
        if stmt.cash_from_investing is not None:
            val("cfi", c, stmt.cash_from_investing, sty.num_sub)
        else:
            fml("cfi", c,
                f"=SUM({_cx}{_inv_start}:{_cx}{CF['cfi'] - 1})", sty.num_sub, _cfi)

        val("debt_raised", c, stmt.debt_raised)
        val("debt_repaid", c, stmt.debt_repaid)
        val("dividends",   c, stmt.dividends_paid)
        val("sh_issue",    c, stmt.share_issuance)
        val("buyback",     c, stmt.share_buyback)
        _fin_start = CF["fin_hdr"] + 1
        if stmt.cash_from_financing is not None:
            val("cff", c, stmt.cash_from_financing, sty.num_sub)
        else:
            fml("cff", c,
                f"=SUM({_cx}{_fin_start}:{_cx}{CF['cff'] - 1})", sty.num_sub, _cff)

        fml("net_change", c,
            net_change_in_cash(CF["cfo"], CF["cfi"], CF["cff"], _cx), sty.num_sub, _net_chg)
        val("open_cash", c, stmt.opening_cash)
        if "open_cash" in CF:
            fml("close_cash", c,
                closing_cash(CF["open_cash"], CF["net_change"], _cx), sty.num_sub, _close)
        else:
            val("close_cash", c, stmt.closing_cash or _close, sty.num_sub)
        fml("fcf", c,
            free_cash_flow(CF["cfo"], CF.get("capex", CF["cfi"]), _cx), sty.num_sub, _fcf)

        # CF reconciliation check - cross-reference BS closing cash
        if "cash" in BS:
            fml("cf_check", c,
                f"=IF(ABS({_cx}{CF['close_cash']}-'{SH_BS}'!{_cx}{BS['cash']})<1,"
                f'"OK","CF RECONCILIATION ERROR")',
                sty.pass_fmt)

    # ── Source Citations Column ────────────────────────────────────────────────
    _merged_cit_cf: dict = {}
    for _s in statements:
        if _s.citations:
            _merged_cit_cf.update(_s.citations)
    if _merged_cit_cf:
        _src_col = data_cols[-1] + 1
        ws.set_column(_src_col, _src_col, 7)
        ws.write(0, _src_col, "Src", sty.cite_header)
        for _field, _row in CF.items():
            _cit = _merged_cit_cf.get(_field)
            if _cit:
                ws.write(_row - 1, _src_col, _cit, sty.cite)

    return ws


# ── Sheet: Ratios ─────────────────────────────────────────────────────────────

def _build_ratios(wb: xlsxwriter.Workbook, sty: StyleBook, years: List[int],
                  eps_mult: int = 1, red_flags: Optional[List[Dict]] = None):
    ws = wb.add_worksheet(SH_RT)
    ws.freeze_panes(2, 1)
    ws.hide_gridlines(2)
    ws.set_column(0, 0, 36)

    data_cols = _data_cols(years)
    for i, yr in enumerate(years):
        ws.set_column(data_cols[i], data_cols[i], 14)
        ws.write(0, data_cols[i], str(yr), sty.col_header)

    ws.write(0, 0, "FINANCIAL RATIOS", sty.col_header)

    def lbl(row: int, text: str, fmt=None):
        ws.write(row - 1, 0, text, fmt or sty.line_label)

    def xr(sheet: str, row_key: int, col_idx: int) -> str:
        """Cross-sheet reference using row number from row map."""
        cx = col_letter(col_idx + 1)
        return f"'{sheet}'!{cx}{row_key}"

    def fml_pct(row: int, col_idx: int, formula: str):
        ws.write_formula(row - 1, col_idx, formula, sty.pct)

    def fml_num(row: int, col_idx: int, formula: str):
        ws.write_formula(row - 1, col_idx, formula, sty.num)

    # Row layout
    R = {
        "liq_hdr": 2,
        "cr": 3, "qr": 4, "cash_r": 5, "wc_days": 6,
        "prof_hdr": 8,
        "gross_m": 9, "ebitda_m": 10, "ebit_m": 11, "net_m": 12,
        "roe": 13, "roa": 14, "roce": 15,
        "lev_hdr": 17,
        "de": 18, "nd_ebitda": 19, "int_cov": 20, "debt_ebitda": 21,
        "eff_hdr": 23,
        "asset_to": 24, "inv_to": 25, "dio": 26, "dso": 27, "dpo": 28, "ccc": 29,
        "pershare_hdr": 31,
        "eps_r": 32, "bvps": 33, "fcf_per": 34, "dps_r": 35,
        "dupont_hdr": 37,
        "dp_nm": 38, "dp_at": 39, "dp_em": 40, "dp_roe": 41,
    }

    # Labels
    lbl(R["liq_hdr"], "A.  LIQUIDITY RATIOS", sty.section_label)
    lbl(R["cr"],      "Current Ratio (x)")
    lbl(R["qr"],      "Quick Ratio (x)")
    lbl(R["cash_r"],  "Cash Ratio (x)")
    lbl(R["wc_days"], "Working Capital Days")

    lbl(R["prof_hdr"], "B.  PROFITABILITY RATIOS", sty.section_label)
    lbl(R["gross_m"],  "Gross Margin %")
    lbl(R["ebitda_m"], "EBITDA Margin %")
    lbl(R["ebit_m"],   "EBIT Margin %")
    lbl(R["net_m"],    "Net Profit Margin %")
    lbl(R["roe"],      "Return on Equity (ROE) %")
    lbl(R["roa"],      "Return on Assets (ROA) %")
    lbl(R["roce"],     "Return on Capital Employed (ROCE) %")

    lbl(R["lev_hdr"],    "C.  LEVERAGE RATIOS", sty.section_label)
    lbl(R["de"],         "Debt / Equity Ratio (x)")
    lbl(R["nd_ebitda"],  "Net Debt / EBITDA (x)")
    lbl(R["int_cov"],    "Interest Coverage Ratio (x)")
    lbl(R["debt_ebitda"],"Total Debt / EBITDA (x)")

    lbl(R["eff_hdr"],  "D.  EFFICIENCY RATIOS", sty.section_label)
    lbl(R["asset_to"], "Asset Turnover (x)")
    lbl(R["inv_to"],   "Inventory Turnover (x)")
    lbl(R["dio"],      "Days Inventory Outstanding (DIO)")
    lbl(R["dso"],      "Days Sales Outstanding (DSO)")
    lbl(R["dpo"],      "Days Payable Outstanding (DPO)")
    lbl(R["ccc"],      "Cash Conversion Cycle (CCC)")

    lbl(R["pershare_hdr"], "E.  PER SHARE DATA", sty.section_label)
    lbl(R["eps_r"],    "EPS (Basic)")
    lbl(R["bvps"],     "Book Value Per Share")
    lbl(R["fcf_per"],  "Free Cash Flow Per Share")
    lbl(R["dps_r"],    "Dividends Per Share")

    lbl(R["dupont_hdr"], "F.  DUPONT ANALYSIS (ROE = NM × AT × EM)", sty.section_label)
    lbl(R["dp_nm"],   "Net Margin")
    lbl(R["dp_at"],   "Asset Turnover")
    lbl(R["dp_em"],   "Equity Multiplier (Total Assets / Equity)")
    lbl(R["dp_roe"],  "DuPont ROE (cross-check)", sty.subtotal_label)

    # Formulas per year
    for i, c in enumerate(data_cols):
        # Cross-sheet shorthand
        # Use .get(key, 0) for optional rows - row 0 is invalid in Excel but
        # all formulas below use IFERROR() which catches the resulting #REF! error.
        rev      = xr(SH_IS, IS.get("revenue",       0), c)
        gp       = xr(SH_IS, IS.get("gross_profit",  0), c)
        ebitda   = xr(SH_IS, IS.get("ebitda",        0), c)
        ebit_v   = xr(SH_IS, IS.get("ebit",          0), c)
        pat_v    = xr(SH_IS, IS.get("pat",            0), c)
        int_v    = xr(SH_IS, IS.get("interest",       0), c)
        cogs_v   = xr(SH_IS, IS.get("cogs",           0), c)
        shares_v = xr(SH_IS, IS.get("shares",         0), c)
        dps_v    = xr(SH_IS, IS.get("dps",            0), c)

        ca     = xr(SH_BS, BS.get("total_ca",     0), c)
        cl     = xr(SH_BS, BS.get("total_cl",     0), c)
        inv    = xr(SH_BS, BS.get("inventory",    0), c)
        cash_v = xr(SH_BS, BS.get("cash",         0), c)
        sti    = xr(SH_BS, BS.get("sti",          0), c)
        recv   = xr(SH_BS, BS.get("receivables",  0), c)
        pay    = xr(SH_BS, BS.get("payables",     0), c)
        ta     = xr(SH_BS, BS.get("total_assets", 0), c)
        eq     = xr(SH_BS, BS.get("total_equity", 0), c)
        ltd    = xr(SH_BS, BS.get("lt_debt",      0), c)
        stb    = xr(SH_BS, BS.get("st_borr",      0), c)
        wc     = xr(SH_BS, BS.get("wc",           0), c)
        nd     = xr(SH_BS, BS.get("net_debt",     0), c)

        fcf    = xr(SH_CF, CF.get("fcf",          0), c)

        def w_pct(r: int, f: str): fml_pct(r, c, f)
        def w_num(r: int, f: str): fml_num(r, c, f)

        # Liquidity
        w_num(R["cr"],      f"=IFERROR({ca}/{cl},0)")
        w_num(R["qr"],      f"=IFERROR(({ca}-{inv})/{cl},0)")
        w_num(R["cash_r"],  f"=IFERROR(({cash_v}+{sti})/{cl},0)")
        w_num(R["wc_days"], f"=IFERROR({wc}/{rev}*365,0)")

        # Profitability
        w_pct(R["gross_m"],  f"=IFERROR({gp}/{rev},0)")
        w_pct(R["ebitda_m"], f"=IFERROR({ebitda}/{rev},0)")
        w_pct(R["ebit_m"],   f"=IFERROR({ebit_v}/{rev},0)")
        w_pct(R["net_m"],    f"=IFERROR({pat_v}/{rev},0)")
        w_pct(R["roe"],      f"=IFERROR({pat_v}/{eq},0)")
        w_pct(R["roa"],      f"=IFERROR({pat_v}/{ta},0)")
        w_pct(R["roce"],     f"=IFERROR({ebit_v}/({ta}-{cl}),0)")

        # Leverage
        total_debt = f"({ltd}+{stb})"
        w_num(R["de"],         f"=IFERROR({total_debt}/{eq},0)")
        w_num(R["nd_ebitda"],  f"=IFERROR({nd}/{ebitda},0)")
        w_num(R["int_cov"],    f"=IFERROR({ebit_v}/{int_v},0)")
        w_num(R["debt_ebitda"],f"=IFERROR({total_debt}/{ebitda},0)")

        # Efficiency
        w_num(R["asset_to"], f"=IFERROR({rev}/{ta},0)")
        w_num(R["inv_to"],   f"=IFERROR({cogs_v}/{inv},0)")
        w_num(R["dio"],      f"=IFERROR({inv}/{cogs_v}*365,0)")
        w_num(R["dso"],      f"=IFERROR({recv}/{rev}*365,0)")
        w_num(R["dpo"],      f"=IFERROR({pay}/{cogs_v}*365,0)")
        # CCC cell references (same sheet)
        dio_ref = f"{col_letter(c+1)}{R['dio']}"
        dso_ref = f"{col_letter(c+1)}{R['dso']}"
        dpo_ref = f"{col_letter(c+1)}{R['dpo']}"
        w_num(R["ccc"], f"={dio_ref}+{dso_ref}-{dpo_ref}")

        # Per Share — multiply by eps_mult to convert stored unit (Crores/Millions/Billions)
        # to single currency units. Shares are always stored in Millions.
        # Millions×1, Crores×10, Billions×1000.
        _m = f"*{eps_mult}" if eps_mult != 1 else ""
        w_num(R["eps_r"],   f"=IFERROR({pat_v}/{shares_v}{_m},0)")
        w_num(R["bvps"],    f"=IFERROR({eq}/{shares_v}{_m},0)")
        w_num(R["fcf_per"], f"=IFERROR({fcf}/{shares_v}{_m},0)")
        w_num(R["dps_r"],   f"={dps_v}")

        # DuPont
        nm_ref  = f"{col_letter(c+1)}{R['dp_nm']}"
        at_ref  = f"{col_letter(c+1)}{R['dp_at']}"
        em_ref  = f"{col_letter(c+1)}{R['dp_em']}"
        w_pct(R["dp_nm"], f"=IFERROR({pat_v}/{rev},0)")
        w_num(R["dp_at"], f"=IFERROR({rev}/{ta},0)")
        w_num(R["dp_em"], f"=IFERROR({ta}/{eq},0)")
        w_pct(R["dp_roe"], f"={nm_ref}*{at_ref}*{em_ref}")

    # ── Section G: Red Flags & Alerts ────────────────────────────────────────
    if red_flags:
        last_col = data_cols[-1] if data_cols else 1
        g_hdr = R["dp_roe"] + 3   # blank gap then header
        ws.write(g_hdr - 1, 0, "G.  RED FLAGS & ALERTS", sty.section_label)
        flag_high_fmt = wb.add_format({
            "font_size": 10, "bold": True,
            "font_color": "#9C0006", "bg_color": "#FFCCCC",
            "align": "left", "border": 1, "border_color": "#C0392B",
        })
        flag_med_fmt = wb.add_format({
            "font_size": 10,
            "font_color": "#7c3a00", "bg_color": "#FFF3CD",
            "align": "left", "italic": True, "border": 1, "border_color": "#d4a017",
        })
        for j, flag in enumerate(red_flags):
            r = g_hdr + 1 + j
            sev = flag.get("severity", "medium")
            fmt = flag_high_fmt if sev == "high" else flag_med_fmt
            desc = f"  FY{flag['year']}  [{flag['metric']}]  {flag['description']}"
            ws.merge_range(r - 1, 0, r - 1, last_col, desc, fmt)
    elif red_flags is not None:
        # Explicitly show "no flags" if list was passed but empty
        g_hdr = R["dp_roe"] + 3
        ws.write(g_hdr - 1, 0, "G.  RED FLAGS & ALERTS", sty.section_label)
        no_flag_fmt = wb.add_format({
            "font_size": 10, "font_color": "#1e8449", "bg_color": "#d5f5e3",
            "align": "left", "italic": True,
        })
        last_col = data_cols[-1] if data_cols else 1
        ws.merge_range(g_hdr, 0, g_hdr, last_col, "  No significant anomalies detected across fiscal years.", no_flag_fmt)

    return ws


# ── Sheet: Verification ───────────────────────────────────────────────────────

def _build_verification(wb: xlsxwriter.Workbook, sty: StyleBook, years: List[int]):
    ws = wb.add_worksheet(SH_VR)
    ws.hide_gridlines(2)
    ws.set_column(0, 0, 40)

    data_cols = _data_cols(years)
    for i, yr in enumerate(years):
        ws.set_column(data_cols[i], data_cols[i], 16)
        ws.write(0, data_cols[i], str(yr), sty.col_header)

    ws.write(0, 0, "VERIFICATION & QUALITY CHECKS", sty.col_header)

    sections = [
        # (row, label, formula_template)
        (2, "1. BALANCE SHEET EQUATION", None),
        (3, "   Total Assets", f"='{SH_BS}'!{{c}}{BS['total_assets']}"),
        (4, "   Total Liabilities + Equity", f"='{SH_BS}'!{{c}}{BS['total_le']}"),
        (5, "   Difference", f"=B3-B4"),
        (6, "   STATUS",
         f'=IF(ABS({{c}}3-{{c}}4)<1,"✓ PASS","✗ FAIL")'),
        (8, "2. CASH FLOW RECONCILIATION", None),
        (9, "   Net Change in Cash (CF Statement)", f"='{SH_CF}'!{{c}}{CF.get('net_change', 0)}"),
        (10, "  Closing - Opening (Balance Sheet)", f"='{SH_CF}'!{{c}}{CF.get('close_cash', 0)}-'{SH_CF}'!{{c}}{CF.get('open_cash', 0)}"),
        (11, "  Difference", "={c}9-{c}10"),
        (12, "  STATUS",
         '=IF(ABS({c}9-{c}10)<1,"✓ PASS","✗ FAIL")'),
        (14, "3. PAT CONSISTENCY (IS vs CF)", None),
        (15, "   PAT (Income Statement)", f"='{SH_IS}'!{{c}}{IS.get('pat', 0)}"),
        (16, "   Net Income (Cash Flow)", f"='{SH_CF}'!{{c}}{CF.get('net_income', 0)}"),
        (17, "   Difference", "={c}15-{c}16"),
        (18, "   STATUS",
         '=IF(ABS({c}15-{c}16)/{c}15<0.05,"✓ PASS","⚠ WARNING >5%")'),
    ]

    for row, label, _ in sections:
        ws.write(row - 1, 0, label,
                 sty.section_label if label[0].isdigit() else sty.line_label)

    for i, c in enumerate(data_cols):
        cx = col_letter(c + 1)

        # BS check
        ws.write_formula(2, c, f"='{SH_BS}'!{cx}{BS['total_assets']}", sty.num)
        ws.write_formula(3, c, f"='{SH_BS}'!{cx}{BS['total_le']}", sty.num)
        ws.write_formula(4, c, f"={cx}3-{cx}4", sty.num)
        ws.write_formula(5, c,
            f'=IF(ABS({cx}3-{cx}4)<1,"✓ PASS","✗ FAIL")',
            sty.pass_fmt)

        # CF reconciliation
        ws.write_formula(8, c, f"='{SH_CF}'!{cx}{CF.get('net_change', 0)}", sty.num)
        if "open_cash" in CF:
            ws.write_formula(9, c,
                f"='{SH_CF}'!{cx}{CF['close_cash']}-'{SH_CF}'!{cx}{CF['open_cash']}",
                sty.num)
        else:
            ws.write_formula(9, c, f"='{SH_CF}'!{cx}{CF.get('close_cash', 0)}", sty.num)
        ws.write_formula(10, c, f"={cx}9-{cx}10", sty.num)
        ws.write_formula(11, c,
            f'=IF(ABS({cx}9-{cx}10)<1,"✓ PASS","✗ FAIL")',
            sty.pass_fmt)

        # PAT consistency
        ws.write_formula(14, c, f"='{SH_IS}'!{cx}{IS.get('pat', 0)}", sty.num)
        ws.write_formula(15, c, f"='{SH_CF}'!{cx}{CF.get('net_income', 0)}", sty.num)
        ws.write_formula(16, c, f"={cx}15-{cx}16", sty.num)
        ws.write_formula(17, c,
            f'=IF(IFERROR(ABS({cx}15-{cx}16)/ABS({cx}15),1)<0.05,'
            f'"✓ PASS","⚠ WARNING >5%")',
            sty.warn_fmt)

    return ws


# ── Sheet: Settings ───────────────────────────────────────────────────────────

def _build_settings(wb: xlsxwriter.Workbook, sty: StyleBook):
    ws = wb.add_worksheet(SH_ST)
    ws.hide_gridlines(2)
    ws.set_column(0, 0, 36)
    ws.set_column(1, 1, 16)
    ws.set_column(2, 2, 40)

    ws.write(0, 0, "SETTINGS & VALUATION ASSUMPTIONS", sty.col_header)
    ws.write(0, 1, "Value", sty.col_header)
    ws.write(0, 2, "Notes", sty.col_header)

    rows = [
        (2, "Risk-Free Rate (Rf)", RISK_FREE_RATE, "Indian 10Y G-Sec yield — update as needed"),
        (3, "Equity Risk Premium (ERP)", EQUITY_RISK_PREMIUM, "Damodaran India ERP estimate"),
        (4, "Beta (β)", DEFAULT_BETA, "Company beta vs Nifty 50 — update for target company"),
        (5, "Corporate Tax Rate", CORPORATE_TAX_RATE, "Indian base rate 25%"),
        (6, "Terminal Growth Rate (g)", TERMINAL_GROWTH_RATE, "Long-run GDP growth assumption"),
        (7, "Pre-Tax Cost of Debt", 0.09, "Interest Expense / Average Debt — update"),
    ]

    for row, label, val, note in rows:
        ws.write(row - 1, 0, label, sty.line_label)
        ws.write_number(row - 1, 1, val, sty.input_cell)
        ws.write(row - 1, 2, note, sty.line_label)

    # Computed values
    ws.write(7, 0, "Cost of Equity (CAPM)", sty.subtotal_label)
    ws.write_formula(7, 1, "=B2+B4*B3", sty.pct)
    ws.write(7, 2, "= Rf + β × ERP", sty.line_label)

    ws.write(8, 0, "After-Tax Cost of Debt", sty.subtotal_label)
    ws.write_formula(8, 1, "=B7*(1-B5)", sty.pct)
    ws.write(8, 2, "= Pre-Tax Cost of Debt × (1 - Tax Rate)", sty.line_label)

    ws.write(10, 0, "Market Cap (₹ Cr) — Input", sty.line_label)
    ws.write_blank(10, 1, sty.input_cell_num)
    ws.write(10, 2, "Enter current market capitalisation", sty.line_label)

    ws.write(11, 0, "Current Share Price — Input", sty.line_label)
    ws.write_blank(11, 1, sty.input_cell_num)

    ws.write(12, 0, "Shares Outstanding (pull from IS)", sty.subtotal_label)
    if "shares" in IS:
        ws.write_formula(12, 1,
            f"=IFERROR('{SH_IS}'!{col_letter(data_cols[-1]+1)}{IS['shares']},\"\")",
            sty.num_int)
    else:
        ws.write_blank(12, 1, sty.input_cell_num)

    return ws


# We need data_cols[-1] at module level for Settings — expose via build_workbook closure
_last_data_col = 1   # fallback; overwritten in build_workbook


# ── Public Entry Point ────────────────────────────────────────────────────────

def _add_insights_to_workbook(path: str, insights: Dict[str, List[str]]) -> None:
    """
    Post-process the finished xlsx to add an Insights panel on each sheet.
    Uses openpyxl (read-write) after xlsxwriter has already closed the file.
    Non-fatal - logs a warning and returns silently on any failure.
    """
    try:
        import openpyxl
        from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

        wb = openpyxl.load_workbook(path)

        HEADER_FILL   = PatternFill("solid", fgColor="0A1628")
        HEADER_FONT   = Font(bold=True, color="E8F0FF", size=9, name="Calibri")
        INSIGHT_FILL  = PatternFill("solid", fgColor="0D1F3C")
        INSIGHT_FONT  = Font(color="A8BED8", size=8, name="Calibri")
        LABEL_FILL    = PatternFill("solid", fgColor="112244")
        LABEL_FONT    = Font(bold=True, color="6B9FD4", size=7, name="Calibri")
        THIN          = Side(style="thin", color="1E3A5F")
        BOX           = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
        BOTTOM_ONLY   = Border(bottom=THIN)

        for sheet_name, sheet_insights in insights.items():
            if not sheet_insights or sheet_name not in wb.sheetnames:
                continue
            ws = wb[sheet_name]

            # Find last used column and last used row
            max_col = ws.max_column or 1
            max_row = ws.max_row or 1

            # Place panel 2 columns to the right of the last data column
            start_col = max_col + 2
            cl = openpyxl.utils.get_column_letter(start_col)      # bullet col
            cv = openpyxl.utils.get_column_letter(start_col + 1)  # text col

            ws.column_dimensions[cl].width = 3
            ws.column_dimensions[cv].width = 58

            n_items    = min(len(sheet_insights), 3)
            panel_rows = 1 + n_items   # header + insight rows

            # Vertically centre the panel in the used rows
            header_row = max(1, (max_row - panel_rows) // 2 + 1)

            # Header row
            hc = ws.cell(row=header_row, column=start_col)
            hc.value     = "KEY INSIGHTS"
            hc.fill      = HEADER_FILL
            hc.font      = HEADER_FONT
            hc.alignment = Alignment(horizontal="center", vertical="center")
            hc.border    = BOX
            ws.row_dimensions[header_row].height = 18

            hc2 = ws.cell(row=header_row, column=start_col + 1)
            hc2.fill   = HEADER_FILL
            hc2.border = BOX

            # Insight rows
            for i, insight_text in enumerate(sheet_insights[:3], start=1):
                row   = header_row + i
                row_h = 42 if len(insight_text) > 100 else 30

                lc = ws.cell(row=row, column=start_col)
                lc.value     = chr(0x25CF)
                lc.fill      = LABEL_FILL
                lc.font      = LABEL_FONT
                lc.alignment = Alignment(horizontal="center", vertical="top")
                lc.border    = BOX

                tc = ws.cell(row=row, column=start_col + 1)
                tc.value     = insight_text
                tc.fill      = INSIGHT_FILL
                tc.font      = INSIGHT_FONT
                tc.alignment = Alignment(wrap_text=True, vertical="top")
                tc.border    = BOX

                ws.row_dimensions[row].height = row_h

        wb.save(path)
        wb.close()
        log.info("Insights panel added to workbook (%d sheets).", len(insights))
    except Exception as exc:
        log.warning("Could not add insights to workbook: %s", exc)


def build_workbook(
    financial_data: FinancialData,
    output_path:    Optional[str] = None,
    insights:       Optional[Dict[str, List[str]]] = None,
    red_flags:      Optional[List[Dict]] = None,
) -> str:
    """
    Build the full Excel workbook from FinancialData.
    If insights is provided, appends an AI insights panel to each relevant sheet.
    Returns the path to the generated .xlsx file.
    """
    with _WB_LOCK:
        return _build_workbook_locked(financial_data, output_path, insights, red_flags or [])


def _build_workbook_locked(
    financial_data: FinancialData,
    output_path:    Optional[str],
    insights:       Optional[Dict[str, List[str]]],
    red_flags:      Optional[List[Dict]] = None,
) -> str:
    """Inner implementation — called only while _WB_LOCK is held."""
    years = financial_data.sorted_years()
    if not years:
        raise ValueError("FinancialData has no fiscal_years — cannot build workbook.")

    if output_path is None:
        safe_name = financial_data.company_name.replace(" ", "_").replace("/", "-")
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = str(EXCEL_DIR / f"{safe_name}_{ts}.xlsx")

    global data_cols, _last_data_col
    data_cols = _data_cols(years)
    _last_data_col = data_cols[-1]

    log.info(f"Building Excel workbook → {output_path}")

    wb = xlsxwriter.Workbook(output_path)
    sty = StyleBook(wb)

    # Align statements to years (insert None-filled stubs for missing years)
    def align(stmts, cls):
        by_year = {s.fiscal_year: s for s in stmts}
        return [by_year.get(yr, cls(fiscal_year=yr)) for yr in years]

    income_stmts = align(financial_data.income_statements, IncomeStatement)
    balance_sheets = align(financial_data.balance_sheets, BalanceSheet)
    cash_flows = align(financial_data.cash_flow_statements, CashFlowStatement)

    # ── Backfill IS D&A from Cash Flow when extraction misses it ─────────────
    # CF always shows D&A as an explicit add-back — use it as authoritative source.
    cf_da_by_year = {
        cf.fiscal_year: cf.depreciation_amortization
        for cf in cash_flows
        if cf.depreciation_amortization is not None
    }
    income_stmts_fixed = []
    for stmt in income_stmts:
        if stmt.depreciation_amortization is None and stmt.fiscal_year in cf_da_by_year:
            da_val = cf_da_by_year[stmt.fiscal_year]
            log.info("[DA-backfill] FY%s: IS D&A missing, using CF value %.0f", stmt.fiscal_year, da_val)
            stmt = stmt.model_copy(update={"depreciation_amortization": da_val})
        income_stmts_fixed.append(stmt)
    income_stmts = income_stmts_fixed

    from agents.valuation_builder import (
        build_comps_sheet,
        build_dcf_sheet,
        build_ddm_sheet,
        build_wacc_sheet,
    )
    from agents.charts_builder import build_charts_sheet
    from agents.new_sheets_builder import (
        build_beta_regression_sheet,
        build_common_size_sheet,
        build_dupont_sheet,
        build_forecasting_sheet,
        build_var_simulation_sheet,
    )

    # ── Fetch yfinance data (non-fatal) ───────────────────────────────────────
    weekly_stock = None
    weekly_nifty = None
    daily_stock  = None
    ticker_str   = financial_data.ticker

    if ticker_str:
        try:
            import yfinance as yf

            # Normalise to NSE ticker if no suffix
            if not any(ticker_str.upper().endswith(s) for s in (".NS", ".BO", ".BSE")):
                ticker_str = ticker_str + ".NS"

            log.info(f"Fetching yfinance data for {ticker_str}")
            weekly_stock = yf.download(ticker_str, period="2y", interval="1wk",
                                       progress=False, auto_adjust=True)
            weekly_nifty = yf.download("^NSEI",    period="2y", interval="1wk",
                                       progress=False, auto_adjust=True)
            daily_stock  = yf.download(ticker_str, period="2y", interval="1d",
                                       progress=False, auto_adjust=True)

            if weekly_stock.empty or weekly_nifty.empty:
                log.warning(f"yfinance returned empty data for {ticker_str}")
                weekly_stock = weekly_nifty = daily_stock = None
        except Exception as exc:
            log.warning(f"yfinance fetch failed ({ticker_str}): {exc}")
            weekly_stock = weekly_nifty = daily_stock = None

    # ── Per-share unit multiplier ─────────────────────────────────────────────
    # Shares Outstanding are always stored in Millions.
    # Monetary values (PAT, Equity, FCF) are stored in the user-selected unit.
    # EPS = PAT / Shares needs this multiplier to yield single currency units per share.
    _unit = (financial_data.unit or "Millions").strip()
    _eps_mult: int = {"Crores": 10, "Billions": 1000, "Lakhs": 0}.get(_unit, 1)
    # Lakhs: 1 Lakh = 0.1 Mn → multiplier < 1, not supported as int; treat as 1 (rare)
    if _eps_mult == 0:
        _eps_mult = 1

    # ── Extraction confidence (average IS confidence across years) ────────────
    conf_vals = [s.extraction_confidence for s in income_stmts if s.extraction_confidence is not None]
    _confidence: Optional[float] = round(sum(conf_vals) / len(conf_vals), 3) if conf_vals else None

    # ── Build sheets ──────────────────────────────────────────────────────────
    _build_cover(wb, sty, financial_data.company_name, years, confidence=_confidence)
    _build_is(wb, sty, income_stmts, years, eps_mult=_eps_mult)
    _build_bs(wb, sty, balance_sheets, years)
    _build_cf(wb, sty, cash_flows, years)
    build_common_size_sheet(wb, sty, years, income_stmts, balance_sheets)
    _build_ratios(wb, sty, years, eps_mult=_eps_mult, red_flags=red_flags or [])
    build_forecasting_sheet(wb, sty, years, income_stmts)
    build_beta_regression_sheet(wb, sty, years,
                                ticker=ticker_str,
                                weekly_stock=weekly_stock,
                                weekly_nifty=weekly_nifty)
    build_wacc_sheet(wb, sty, years)
    build_dcf_sheet(wb, sty, years, eps_mult=_eps_mult)
    build_ddm_sheet(wb, sty, years)
    build_comps_sheet(wb, sty, years, eps_mult=_eps_mult)
    build_var_simulation_sheet(wb, sty, years,
                               ticker=ticker_str,
                               daily_stock=daily_stock)
    build_dupont_sheet(wb, sty, years)
    _build_verification(wb, sty, years)
    _build_settings(wb, sty)
    build_charts_sheet(wb, sty, years,
                       income_stmts=income_stmts,
                       balance_sheets=balance_sheets,
                       cash_flows=cash_flows)

    wb.close()
    log.info(f"Workbook saved: {output_path}")

    if insights:
        _add_insights_to_workbook(output_path, insights)

    return output_path
