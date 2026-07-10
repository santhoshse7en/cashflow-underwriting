from __future__ import annotations

from datetime import date

from app.classifier import classify_transactions, count_salary_months, group_by_category
from app.models import AnalysisResult, RiskBand, Transaction, TransactionCategory

_BASE_SCORE = 500
_SCORE_MIN = 300
_SCORE_MAX = 900

_BOUNCE_PENALTY = 60
_MAX_BOUNCE_PENALTY = 240
_NEGATIVE_BALANCE_PENALTY = 150
_CASH_WITHDRAWAL_PENALTY_WEIGHT = 200  # applied against ratio above threshold
_CASH_WITHDRAWAL_RATIO_THRESHOLD = 0.4
_AVG_BALANCE_DIVISOR = 2000.0
_AVG_BALANCE_CAP_POINTS = 150
_SALARY_REGULARITY_BONUS = 100
_SALARY_MIN_MONTH_COVERAGE = 0.8


def _months_in_period(start: date, end: date) -> int:
    return (end.year - start.year) * 12 + (end.month - start.month) + 1


def analyze_transactions(transactions: list[Transaction]) -> AnalysisResult:
    if not transactions:
        raise ValueError("cannot analyze an empty transaction list")

    transactions = sorted(transactions, key=lambda t: t.txn_date)
    classify_transactions(transactions)

    period_start = transactions[0].txn_date
    period_end = transactions[-1].txn_date

    balances = [t.balance for t in transactions if t.balance is not None]
    avg_balance = sum(balances) / len(balances) if balances else 0.0
    min_balance = min(balances) if balances else 0.0
    max_balance = max(balances) if balances else 0.0

    grouped = group_by_category(transactions)
    bounce_count = len(grouped[TransactionCategory.BOUNCE])
    salary_txns = grouped[TransactionCategory.SALARY_CREDIT]
    salary_credit_count = len(salary_txns)
    salary_months_detected = count_salary_months(transactions)

    total_emi_outflow = sum(t.debit for t in grouped[TransactionCategory.EMI_OUTFLOW])
    total_cash_withdrawal = sum(t.debit for t in grouped[TransactionCategory.CASH_WITHDRAWAL])
    total_debit = sum(t.debit for t in transactions)
    cash_withdrawal_ratio = total_cash_withdrawal / total_debit if total_debit > 0 else 0.0

    red_flags: list[str] = []
    score = _BASE_SCORE

    balance_points = min(avg_balance / _AVG_BALANCE_DIVISOR, 1.0) * _AVG_BALANCE_CAP_POINTS
    score += balance_points

    if min_balance < 0:
        score -= _NEGATIVE_BALANCE_PENALTY
        red_flags.append(f"Account went negative during the period (min balance {min_balance:,.2f})")

    bounce_penalty = min(bounce_count * _BOUNCE_PENALTY, _MAX_BOUNCE_PENALTY)
    score -= bounce_penalty
    if bounce_count > 0:
        red_flags.append(f"{bounce_count} bounced transaction(s) detected in the period")

    period_months = max(_months_in_period(period_start, period_end), 1)
    salary_coverage = salary_months_detected / period_months
    if salary_coverage >= _SALARY_MIN_MONTH_COVERAGE:
        score += _SALARY_REGULARITY_BONUS
    elif salary_credit_count == 0:
        red_flags.append("No stable salary credit detected in the period")
    else:
        red_flags.append("Salary credits detected but not consistent across the period")

    if cash_withdrawal_ratio > _CASH_WITHDRAWAL_RATIO_THRESHOLD:
        penalty = (cash_withdrawal_ratio - _CASH_WITHDRAWAL_RATIO_THRESHOLD) * _CASH_WITHDRAWAL_PENALTY_WEIGHT
        score -= penalty
        red_flags.append(f"High cash withdrawal ratio ({cash_withdrawal_ratio:.0%} of total outflows)")

    score = max(_SCORE_MIN, min(_SCORE_MAX, round(score)))

    if score >= 700:
        risk_band = RiskBand.LOW
    elif score >= 500:
        risk_band = RiskBand.MEDIUM
    else:
        risk_band = RiskBand.HIGH

    return AnalysisResult(
        period_start=period_start,
        period_end=period_end,
        transaction_count=len(transactions),
        avg_balance=round(avg_balance, 2),
        min_balance=round(min_balance, 2),
        max_balance=round(max_balance, 2),
        bounce_count=bounce_count,
        salary_credit_count=salary_credit_count,
        salary_months_detected=salary_months_detected,
        total_emi_outflow=round(total_emi_outflow, 2),
        cash_withdrawal_ratio=round(cash_withdrawal_ratio, 4),
        cash_flow_score=score,
        risk_band=risk_band,
        red_flags=red_flags,
    )
