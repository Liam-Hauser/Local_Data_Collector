from db.models.sql_alchemy_base import Base
from sqlalchemy import Column, Integer, String, Float, DateTime, Index

class IncomeStatementORM(Base):
    __tablename__ = 'income_statement'

    id = Column(Integer, primary_key=True, autoincrement=True)
    symbol = Column(String)
    period_type = Column(String)
    fiscal_date_ending = Column(DateTime)
    reported_currency = Column(String)
    gross_profit = Column(Float, nullable=True)
    total_revenue = Column(Float, nullable=True)
    cost_of_revenue = Column(Float, nullable=True)
    cost_of_goods_and_services_sold = Column(Float, nullable=True)
    operating_income = Column(Float, nullable=True)
    selling_general_and_administrative = Column(Float, nullable=True)
    research_and_development = Column(Float, nullable=True)
    operating_expenses = Column(Float, nullable=True)
    investment_income_net = Column(Float, nullable=True)
    net_interest_income = Column(Float, nullable=True)
    interest_income = Column(Float, nullable=True)
    interest_expenses = Column(Float, nullable=True)
    non_interest_income = Column(Float, nullable=True)
    other_non_operating_income = Column(Float, nullable=True)
    depreciation = Column(Float, nullable=True)
    depreciation_and_amortization = Column(Float, nullable=True)
    income_before_tax = Column(Float, nullable=True)
    income_tax_expense = Column(Float, nullable=True)
    interest_and_debt_expense = Column(Float, nullable=True)
    net_income_from_continuing_operations = Column(Float, nullable=True)
    comprehensive_income_net_of_tax = Column(Float, nullable=True)
    ebit = Column(Float, nullable=True)
    ebitda = Column(Float, nullable=True)
    net_income = Column(Float, nullable=True)

    __table_args__ = (
        Index("idx_income_statement_symbol", 'symbol'),
    )