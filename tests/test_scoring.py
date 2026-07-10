from datetime import date

import pytest

from app.models import RiskBand, Transaction
from app.scoring import analyze_transactions


def _txn(day, month, description, debit=0.0, credit=0.0, balance=None):
    return Transaction(
        txn_date=date(2026, month, day),
        description=description,
        debit=debit,
        credit=credit,
        balance=balance,
    )


def test_analyze_transactions_raises_on_empty_list():
    with pytest.raises(ValueError):
        analyze_transactions([])


def test_healthy_profile_scores_low_risk():
    transactions = [
        _txn(1, 1, "Salary Credit - ABC Corp", credit=45000, balance=95000),
        _txn(5, 1, "EMI - Loan A/c 12345", debit=8000, balance=87000),
        _txn(1, 2, "Salary Credit - ABC Corp", credit=45000, balance=124000),
        _txn(5, 2, "EMI - Loan A/c 12345", debit=8000, balance=116000),
        _txn(1, 3, "Salary Credit - ABC Corp", credit=45000, balance=153000),
        _txn(5, 3, "EMI - Loan A/c 12345", debit=8000, balance=145000),
    ]

    result = analyze_transactions(transactions)

    assert result.salary_months_detected == 3
    assert result.bounce_count == 0
    assert result.risk_band == RiskBand.LOW
    assert result.cash_flow_score >= 700
    assert result.red_flags == []


def test_risky_profile_flags_bounces_and_negative_balance():
    transactions = [
        _txn(1, 1, "Cash Deposit", credit=2000, balance=2000),
        _txn(3, 1, "ACH Return - Insufficient Funds", debit=500, balance=1500),
        _txn(5, 1, "ACH Return - Insufficient Funds", debit=500, balance=-200),
        _txn(10, 1, "ATM CASH WDL", debit=5000, balance=-5200),
        _txn(15, 1, "ATM CASH WDL", debit=4000, balance=-9200),
    ]

    result = analyze_transactions(transactions)

    assert result.bounce_count == 2
    assert result.min_balance < 0
    assert result.risk_band == RiskBand.HIGH
    assert any("negative" in flag.lower() for flag in result.red_flags)
    assert any("bounced" in flag.lower() for flag in result.red_flags)
    assert any("cash withdrawal" in flag.lower() for flag in result.red_flags)
