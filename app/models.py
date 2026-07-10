from __future__ import annotations

from datetime import date
from enum import Enum

from pydantic import BaseModel


class TransactionCategory(str, Enum):
    SALARY_CREDIT = "salary_credit"
    EMI_OUTFLOW = "emi_outflow"
    BOUNCE = "bounce"
    CASH_WITHDRAWAL = "cash_withdrawal"
    OTHER = "other"


class Transaction(BaseModel):
    txn_date: date
    description: str
    debit: float = 0.0
    credit: float = 0.0
    balance: float | None = None
    category: TransactionCategory = TransactionCategory.OTHER


class RiskBand(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class AnalysisResult(BaseModel):
    period_start: date
    period_end: date
    transaction_count: int

    avg_balance: float
    min_balance: float
    max_balance: float

    bounce_count: int
    salary_credit_count: int
    salary_months_detected: int
    total_emi_outflow: float
    cash_withdrawal_ratio: float

    cash_flow_score: int
    risk_band: RiskBand
    red_flags: list[str]
