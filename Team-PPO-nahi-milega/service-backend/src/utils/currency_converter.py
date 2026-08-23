"""
Live FX currency conversion for FinancialData.

Fetches live exchange rates from yfinance using the {FROM}{TO}=X ticker pattern.
Converts all monetary float fields in IS/BS/CF statements.

Non-monetary fields that are intentionally NOT converted:
  - effective_tax_rate (ratio)
  - extraction_confidence (ratio)
  - shares_outstanding (count, in millions)
  - eps_basic / eps_diluted / dividends_per_share (per-share amounts — converted separately)
  - fiscal_year, currency, unit (metadata)
  - extraction_notes (text)
"""

import logging
from typing import Optional

import yfinance as yf

from models.company_data import FinancialData
from models.financial_statements import BalanceSheet, CashFlowStatement, IncomeStatement

logger = logging.getLogger(__name__)

# Fields to skip when converting (ratios, counts, metadata)
_IS_SKIP = frozenset({
    "fiscal_year", "currency", "unit",
    "effective_tax_rate", "extraction_confidence", "extraction_notes",
    "shares_outstanding",
})

_BS_SKIP = frozenset({
    "fiscal_year", "currency", "unit",
    "extraction_confidence", "extraction_notes",
})

_CF_SKIP = frozenset({
    "fiscal_year", "currency", "unit",
    "extraction_confidence", "extraction_notes",
})


def _fetch_fx_rate(from_currency: str, to_currency: str) -> Optional[float]:
    """Fetch live FX rate from yfinance. Returns None on failure."""
    if from_currency.upper() == to_currency.upper():
        return 1.0
    ticker = f"{from_currency.upper()}{to_currency.upper()}=X"
    try:
        data = yf.Ticker(ticker)
        hist = data.history(period="1d")
        if not hist.empty:
            rate = float(hist["Close"].iloc[-1])
            logger.info("FX rate %s -> %s: %.6f", from_currency, to_currency, rate)
            return rate
        # Fallback: try fast_info
        info = data.fast_info
        rate = getattr(info, "last_price", None)
        if rate:
            logger.info("FX rate (fast_info) %s -> %s: %.6f", from_currency, to_currency, rate)
            return float(rate)
    except Exception as exc:
        logger.warning("yfinance FX fetch failed for %s: %s", ticker, exc)
    return None


def _convert_value(v: Optional[float], rate: float) -> Optional[float]:
    if v is None:
        return None
    return round(v * rate, 4)


def _convert_is(stmt: IncomeStatement, rate: float, to_currency: str) -> IncomeStatement:
    data = stmt.model_dump()
    for field in type(stmt).model_fields:
        if field in _IS_SKIP:
            continue
        # All monetary fields (including per-share) scaled by FX rate
        data[field] = _convert_value(data.get(field), rate)
    data["currency"] = to_currency
    return IncomeStatement.model_validate(data)


def _convert_bs(stmt: BalanceSheet, rate: float, to_currency: str) -> BalanceSheet:
    data = stmt.model_dump()
    for field in type(stmt).model_fields:
        if field in _BS_SKIP:
            continue
        data[field] = _convert_value(data.get(field), rate)
    data["currency"] = to_currency
    return BalanceSheet.model_validate(data)


def _convert_cf(stmt: CashFlowStatement, rate: float, to_currency: str) -> CashFlowStatement:
    data = stmt.model_dump()
    for field in type(stmt).model_fields:
        if field in _CF_SKIP:
            continue
        data[field] = _convert_value(data.get(field), rate)
    data["currency"] = to_currency
    return CashFlowStatement.model_validate(data)


def convert_financial_data(fd: FinancialData, target_currency: str) -> FinancialData:
    """
    Convert all monetary values in fd to target_currency using live FX rates.
    Returns the same fd object (mutated) with updated currency and converted values.
    If FX rate cannot be fetched, logs a warning and returns fd unchanged.
    """
    source_currency = fd.currency.upper()
    target_currency = target_currency.upper()

    if source_currency == target_currency:
        return fd

    rate = _fetch_fx_rate(source_currency, target_currency)
    if rate is None:
        logger.warning(
            "Could not fetch FX rate %s->%s; skipping currency conversion.",
            source_currency, target_currency,
        )
        return fd

    logger.info(
        "Converting %s financial data from %s to %s at rate %.6f",
        fd.company_name, source_currency, target_currency, rate,
    )

    fd.income_statements = [
        _convert_is(s, rate, target_currency) for s in fd.income_statements
    ]
    fd.balance_sheets = [
        _convert_bs(s, rate, target_currency) for s in fd.balance_sheets
    ]
    fd.cash_flow_statements = [
        _convert_cf(s, rate, target_currency) for s in fd.cash_flow_statements
    ]
    fd.currency = target_currency

    return fd
