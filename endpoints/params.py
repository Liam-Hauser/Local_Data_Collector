"""
endpoints/params.py
===================
Pydantic models defining the input parameters for each endpoint.

Rules
─────
• Required fields  — no default (default=...)    → shown in "Required" group
• Optional fields  — Optional[T] = None or value → shown in "Optional" group

Field() extras used by the GUI
──────────────────────────────
  title="…"        label text  (default: field name title-cased)
  description="…"  tooltip + placeholder

Supported Python types → widgets
─────────────────────────────────
  str           → QLineEdit
  int           → QSpinBox
  float         → QDoubleSpinBox
  bool          → QCheckBox
  datetime.date → QDateEdit (calendar popup)
  Optional[X]   → same widget as X, in the Optional section
"""

from __future__ import annotations

from typing import Optional, Literal

from pydantic import BaseModel, Field


# ── Theta Data — Options ─────────────────────────────────────────────

# docs: https://docs.thetadata.us/operations/option_history_eod.html
class OptionsEODParams(BaseModel):
    symbol: str = Field(title="Symbol", description="e.g. SPY")
    start_date: str = Field(title="Start Date", description="e.g. 2019-01-01, format: YYYY-MM-DD")
    end_date: str = Field(title="End Date", description="e.g. 2019-12-31, format: YYYY-MM-DD")
    expiration: Optional[str] = Field(default="*",title="Expiration", description="e.g. 2025-01-01, format: YYYY-MM-DD")
    strike: Optional[int] = Field(default=None,title="Strike", description="e.g. 10, in dollars")
    right: Optional[str] = Field(default=None,title="Right", description="e.g. call, put or both")
    strike_range: Optional[int] = Field(default=None,title="Strike Range", description="e.g. 10 for 10 dollars around spot price")

# docs: https://docs.thetadata.us/operations/option_list_expirations.html
class ExpirationsParams(BaseModel):
    symbol: str = Field(title="Symbol", description="e.g. SPX")

# docs: https://docs.thetadata.us/operations/option_list_strikes.html
class StrikesParams(BaseModel):
    symbol: str = Field(title="Symbol", description="e.g. SPY")
    expiration: str = Field(title="Expiration", description="e.g. 2019-12-31, format: YYYY-MM-DD")


# ── Theta Data — Stock ───────────────────────────────────────────────

# docs: https://docs.thetadata.us/operations/stock_history_eod.html
class StockEODParams(BaseModel):
    symbol: str = Field(title="Symbol", description="e.g. AAPL")
    start_date: str = Field(title="Start Date", description="e.g. 2019-01-01, format: YYYY-MM-DD")
    end_date: str = Field(title="End Date", description="e.g. 2019-12-31, format: YYYY-MM-DD")


# ── Alpha Advantage ─────────────────────────────────────────────
# docs: https://www.alphavantage.co/documentation/

class IncomeStatementParams(BaseModel):
    symbol: str = Field(title="Symbol", description="e.g. AAPL")
    period_type: Literal["annual", "quarterly"] = Field(title="Period Type", description="e.g. quarterly, annual")

class BalanceSheetParams(BaseModel):
    symbol: str = Field(title="Symbol", description="e.g. AAPL")
    period_type: Literal["annual", "quarterly"] = Field(title="Period Type", description="e.g. quarterly, annual")

class CashFlowParams(BaseModel):
    symbol: str = Field(title="Symbol", description="e.g. AAPL")
    period_type: Literal["annual", "quarterly"] = Field(title="Period Type", description="e.g. quarterly, annual")