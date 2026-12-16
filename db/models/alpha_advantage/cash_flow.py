from db.models.sql_alchemy_base import Base
from sqlalchemy import Column, Integer, String, Float, DateTime, Index

class CashFlowORM(Base):
    __tablename__ = 'cash_flow'

    id                                                                   = Column(Integer, primary_key=True, autoincrement=True)
    symbol                                                               = Column(String)
    period_type = Column(String)
    fiscal_date_ending                                                   = Column(DateTime)
    reported_currency                                                    = Column(String)
    operating_cashflow                                                   = Column(Float, nullable=True)
    payments_for_operating_activities                                    = Column(Float, nullable=True)
    proceeds_from_operating_activities                                   = Column(Float, nullable=True)
    change_in_operating_liabilities                                      = Column(Float, nullable=True)
    change_in_operating_assets                                           = Column(Float, nullable=True)
    depreciation_depletion_and_amortization                              = Column(Float, nullable=True)
    capital_expenditures                                                 = Column(Float, nullable=True)
    change_in_receivables                                                = Column(Float, nullable=True)
    change_in_inventory                                                  = Column(Float, nullable=True)
    profit_loss                                                          = Column(Float, nullable=True)
    cashflow_from_investment                                             = Column(Float, nullable=True)
    cashflow_from_financing                                              = Column(Float, nullable=True)
    proceeds_from_repayments_of_short_term_debt                          = Column(Float, nullable=True)
    payments_for_repurchase_of_common_stock                              = Column(Float, nullable=True)
    payments_for_repurchase_of_equity                                    = Column(Float, nullable=True)
    payments_for_repurchase_of_preferred_stock                           = Column(Float, nullable=True)
    dividend_payout                                                      = Column(Float, nullable=True)
    dividend_payout_common_stock                                         = Column(Float, nullable=True)
    dividend_payout_preferred_stock                                      = Column(Float, nullable=True)
    proceeds_from_issuance_of_common_stock                               = Column(Float, nullable=True)
    proceeds_from_issuance_of_long_term_debt_and_capital_securities_net  = Column(Float, nullable=True)
    proceeds_from_issuance_of_preferred_stock                            = Column(Float, nullable=True)
    proceeds_from_repurchase_of_equity                                   = Column(Float, nullable=True)
    proceeds_from_sale_of_treasury_stock                                 = Column(Float, nullable=True)
    stock_based_compensation                                             = Column(Float, nullable=True)
    change_in_cash_and_cash_equivalents                                  = Column(Float, nullable=True)
    change_in_exchange_rate                                              = Column(Float, nullable=True)
    net_income                                                           = Column(Float, nullable=True)

    __table_args__ = (
        Index("idx_cash_flow_symbol", "symbol"),
    )