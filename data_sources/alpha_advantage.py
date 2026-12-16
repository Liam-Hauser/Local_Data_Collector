import requests
from endpoints.params import IncomeStatementParams, BalanceSheetParams, CashFlowParams
from typing import Dict, Iterator, Literal


_NONE_SENTINELS = {None, "None", "none", "null", "", "-"}


def _to_float(val) -> float | None:
    if val in _NONE_SENTINELS:
        return None
    try:
        return float(val)
    except (ValueError, TypeError):
        return None


_INCOME_KEY_MAP = {
    "fiscalDateEnding":                  "fiscal_date_ending",
    "reportedCurrency":                  "reported_currency",
    "grossProfit":                       "gross_profit",
    "totalRevenue":                      "total_revenue",
    "costOfRevenue":                     "cost_of_revenue",
    "costOfGoodsAndServicesSold":        "cost_of_goods_and_services_sold",
    "operatingIncome":                   "operating_income",
    "sellingGeneralAndAdministrative":   "selling_general_and_administrative",
    "researchAndDevelopment":            "research_and_development",
    "operatingExpenses":                 "operating_expenses",
    "investmentIncomeNet":               "investment_income_net",
    "netInterestIncome":                 "net_interest_income",
    "interestIncome":                    "interest_income",
    "interestExpenses":                  "interest_expenses",
    "nonInterestIncome":                 "non_interest_income",
    "otherNonOperatingIncome":           "other_non_operating_income",
    "depreciation":                      "depreciation",
    "depreciationAndAmortization":       "depreciation_and_amortization",
    "incomeBeforeTax":                   "income_before_tax",
    "incomeTaxExpense":                  "income_tax_expense",
    "interestAndDebtExpense":            "interest_and_debt_expense",
    "netIncomeFromContinuingOperations": "net_income_from_continuing_operations",
    "comprehensiveIncomeNetOfTax":       "comprehensive_income_net_of_tax",
    "ebit":                              "ebit",
    "ebitda":                            "ebitda",
    "netIncome":                         "net_income",
}

_BALANCE_SHEET_KEY_MAP = {
    "fiscalDateEnding":                          "fiscal_date_ending",
    "reportedCurrency":                          "reported_currency",
    "totalAssets":                               "total_assets",
    "totalCurrentAssets":                        "total_current_assets",
    "cashAndCashEquivalentsAtCarryingValue":      "cash_and_cash_equivalents_at_carrying_value",
    "cashAndShortTermInvestments":               "cash_and_short_term_investments",
    "inventory":                                 "inventory",
    "currentNetReceivables":                     "current_net_receivables",
    "totalNonCurrentAssets":                     "total_non_current_assets",
    "propertyPlantEquipment":                    "property_plant_equipment",
    "accumulatedDepreciationAmortizationPPE":    "accumulated_depreciation_amortization_ppe",
    "intangibleAssets":                          "intangible_assets",
    "intangibleAssetsExcludingGoodwill":         "intangible_assets_excluding_goodwill",
    "goodwill":                                  "goodwill",
    "investments":                               "investments",
    "longTermInvestments":                       "long_term_investments",
    "shortTermInvestments":                      "short_term_investments",
    "otherCurrentAssets":                        "other_current_assets",
    "otherNonCurrentAssets":                     "other_non_current_assets",
    "totalLiabilities":                          "total_liabilities",
    "totalCurrentLiabilities":                   "total_current_liabilities",
    "currentAccountsPayable":                    "current_accounts_payable",
    "deferredRevenue":                           "deferred_revenue",
    "currentDebt":                               "current_debt",
    "shortTermDebt":                             "short_term_debt",
    "totalNonCurrentLiabilities":                "total_non_current_liabilities",
    "capitalLeaseObligations":                   "capital_lease_obligations",
    "longTermDebt":                              "long_term_debt",
    "currentLongTermDebt":                       "current_long_term_debt",
    "longTermDebtNoncurrent":                    "long_term_debt_noncurrent",
    "shortLongTermDebtTotal":                    "short_long_term_debt_total",
    "otherCurrentLiabilities":                   "other_current_liabilities",
    "otherNonCurrentLiabilities":                "other_non_current_liabilities",
    "totalShareholderEquity":                    "total_shareholder_equity",
    "treasuryStock":                             "treasury_stock",
    "retainedEarnings":                          "retained_earnings",
    "commonStock":                               "common_stock",
    "commonStockSharesOutstanding":              "common_stock_shares_outstanding",
}

_CASH_FLOW_KEY_MAP = {
    "fiscalDateEnding":                                          "fiscal_date_ending",
    "reportedCurrency":                                          "reported_currency",
    "operatingCashflow":                                         "operating_cashflow",
    "paymentsForOperatingActivities":                            "payments_for_operating_activities",
    "proceedsFromOperatingActivities":                           "proceeds_from_operating_activities",
    "changeInOperatingLiabilities":                              "change_in_operating_liabilities",
    "changeInOperatingAssets":                                   "change_in_operating_assets",
    "depreciationDepletionAndAmortization":                      "depreciation_depletion_and_amortization",
    "capitalExpenditures":                                       "capital_expenditures",
    "changeInReceivables":                                       "change_in_receivables",
    "changeInInventory":                                         "change_in_inventory",
    "profitLoss":                                                "profit_loss",
    "cashflowFromInvestment":                                    "cashflow_from_investment",
    "cashflowFromFinancing":                                     "cashflow_from_financing",
    "proceedsFromRepaymentsOfShortTermDebt":                     "proceeds_from_repayments_of_short_term_debt",
    "paymentsForRepurchaseOfCommonStock":                        "payments_for_repurchase_of_common_stock",
    "paymentsForRepurchaseOfEquity":                             "payments_for_repurchase_of_equity",
    "paymentsForRepurchaseOfPreferredStock":                     "payments_for_repurchase_of_preferred_stock",
    "dividendPayout":                                            "dividend_payout",
    "dividendPayoutCommonStock":                                 "dividend_payout_common_stock",
    "dividendPayoutPreferredStock":                              "dividend_payout_preferred_stock",
    "proceedsFromIssuanceOfCommonStock":                         "proceeds_from_issuance_of_common_stock",
    "proceedsFromIssuanceOfLongTermDebtAndCapitalSecuritiesNet": "proceeds_from_issuance_of_long_term_debt_and_capital_securities_net",
    "proceedsFromIssuanceOfPreferredStock":                      "proceeds_from_issuance_of_preferred_stock",
    "proceedsFromRepurchaseOfEquity":                            "proceeds_from_repurchase_of_equity",
    "proceedsFromSaleOfTreasuryStock":                           "proceeds_from_sale_of_treasury_stock",
    "stockBasedCompensation":                                    "stock_based_compensation",
    "changeInCashAndCashEquivalents":                            "change_in_cash_and_cash_equivalents",
    "changeInExchangeRate":                                      "change_in_exchange_rate",
    "netIncome":                                                 "net_income",
}

_STRING_ORM_FIELDS = {"fiscal_date_ending", "reported_currency"}


class AlphaAdvantageSource:
    def __init__(self, api_key: str):
        self.base_url = "https://www.alphavantage.co/query"
        self.api_key  = api_key

    def _request_json(self, params_dict: Dict) -> dict:
        params_dict = {**params_dict, "apikey": self.api_key}
        response = requests.get(self.base_url, params=params_dict)
        if response.status_code != 200:
            raise Exception(
                f"Alpha Vantage request failed [{response.status_code}]: {response.text}"
            )
        data = response.json()
        if "Note" in data:
            raise Exception(f"Alpha Vantage rate-limit: {data['Note']}")
        if "Information" in data:
            raise Exception(f"Alpha Vantage rate-limit: {data['Information']}")
        if "Error Message" in data:
            raise Exception(f"Alpha Vantage error: {data['Error Message']}")
        return data

    @staticmethod
    def _period_key(period_type: str) -> str:
        mapping = {"annual": "annualReports", "quarterly": "quarterlyReports"}
        key = mapping.get(period_type.lower())
        if key is None:
            raise ValueError(
                f"Unknown period_type '{period_type}'. Expected 'annual' or 'quarterly'."
            )
        return key

    @staticmethod
    def _normalise(record: dict, symbol: str, period_type: str , key_map: dict) -> dict:
        out = {"symbol": symbol,
               "period_type": period_type}
        for api_key, orm_key in key_map.items():
            val = record.get(api_key)
            if orm_key in _STRING_ORM_FIELDS:
                out[orm_key] = val
            else:
                out[orm_key] = _to_float(val)
        return out

    def fetch_income_statement(self, params: IncomeStatementParams, verbose: bool) -> Iterator[Dict]:
        if verbose:
            print(f"Collecting data for params: {params}")
        data = self._request_json({"function": "INCOME_STATEMENT", "symbol": params.symbol})
        records = data.get(self._period_key(params.period_type), [])
        return (self._normalise(r, params.symbol, params.period_type, _INCOME_KEY_MAP) for r in records)

    def fetch_balance_sheet(self, params: BalanceSheetParams, verbose: bool) -> Iterator[Dict]:
        if verbose:
            print(f"Collecting data for params: {params}")
        data = self._request_json({"function": "BALANCE_SHEET", "symbol": params.symbol})
        records = data.get(self._period_key(params.period_type), [])
        return (self._normalise(r, params.symbol, params.period_type, _BALANCE_SHEET_KEY_MAP) for r in records)

    def fetch_cash_flow(self, params: CashFlowParams, verbose: bool) -> Iterator[Dict]:
        if verbose:
            print(f"Collecting data for params: {params}")
        data = self._request_json({"function": "CASH_FLOW", "symbol": params.symbol})
        records = data.get(self._period_key(params.period_type), [])
        return (self._normalise(r, params.symbol, params.period_type, _CASH_FLOW_KEY_MAP) for r in records)