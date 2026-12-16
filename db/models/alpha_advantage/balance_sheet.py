from db.models.sql_alchemy_base import Base
from sqlalchemy import Column, Integer, String, Float, DateTime, Index


class BalanceSheetORM(Base):
    __tablename__ = 'balance_sheet'

    id = Column(Integer, primary_key=True, autoincrement=True)
    symbol = Column(String)
    period_type = Column(String)
    fiscal_date_ending = Column(DateTime)
    reported_currency = Column(String)
    total_assets = Column(Float, nullable=True)
    total_current_assets = Column(Float, nullable=True)
    cash_and_cash_equivalents_at_carrying_value = Column(Float, nullable=True)
    cash_and_short_term_investments = Column(Float, nullable=True)
    inventory = Column(Float, nullable=True)
    current_net_receivables = Column(Float, nullable=True)
    total_non_current_assets = Column(Float, nullable=True)
    property_plant_equipment = Column(Float, nullable=True)
    accumulated_depreciation_amortization_ppe = Column(Float, nullable=True)
    intangible_assets = Column(Float, nullable=True)
    intangible_assets_excluding_goodwill = Column(Float, nullable=True)
    goodwill = Column(Float, nullable=True)
    investments = Column(Float, nullable=True)
    long_term_investments = Column(Float, nullable=True)
    short_term_investments = Column(Float, nullable=True)
    other_current_assets = Column(Float, nullable=True)
    other_non_current_assets = Column(Float, nullable=True)
    total_liabilities = Column(Float, nullable=True)
    total_current_liabilities = Column(Float, nullable=True)
    current_accounts_payable = Column(Float, nullable=True)
    deferred_revenue = Column(Float, nullable=True)
    current_debt = Column(Float, nullable=True)
    short_term_debt = Column(Float, nullable=True)
    total_non_current_liabilities = Column(Float, nullable=True)
    capital_lease_obligations = Column(Float, nullable=True)
    long_term_debt = Column(Float, nullable=True)
    current_long_term_debt = Column(Float, nullable=True)
    long_term_debt_noncurrent = Column(Float, nullable=True)
    short_long_term_debt_total = Column(Float, nullable=True)
    other_current_liabilities = Column(Float, nullable=True)
    other_non_current_liabilities = Column(Float, nullable=True)
    total_shareholder_equity = Column(Float, nullable=True)
    treasury_stock = Column(Float, nullable=True)
    retained_earnings = Column(Float, nullable=True)
    common_stock = Column(Float, nullable=True)
    common_stock_shares_outstanding = Column(Float, nullable=True)

    __table_args__ = (
        Index("idx_balance_sheet_symbol", "symbol"),
    )