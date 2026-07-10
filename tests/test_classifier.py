from datetime import date

from app.classifier import classify_transaction, count_salary_months
from app.models import Transaction, TransactionCategory


def _txn(description: str, debit: float = 0.0, credit: float = 0.0, day: int = 1) -> Transaction:
    return Transaction(txn_date=date(2026, 1, day), description=description, debit=debit, credit=credit)


def test_classifies_salary_credit():
    txn = _txn("Salary Credit - ABC Corp", credit=45000)
    assert classify_transaction(txn) == TransactionCategory.SALARY_CREDIT


def test_small_credit_with_salary_keyword_is_not_salary():
    txn = _txn("Salary Advance Request Fee", credit=200)
    assert classify_transaction(txn) == TransactionCategory.OTHER


def test_classifies_emi_outflow():
    txn = _txn("EMI - Loan A/c 12345", debit=8000)
    assert classify_transaction(txn) == TransactionCategory.EMI_OUTFLOW


def test_classifies_bounce():
    txn = _txn("ACH Return - Insufficient Funds", debit=500)
    assert classify_transaction(txn) == TransactionCategory.BOUNCE


def test_classifies_cash_withdrawal():
    txn = _txn("ATM CASH WDL", debit=3000)
    assert classify_transaction(txn) == TransactionCategory.CASH_WITHDRAWAL


def test_classifies_other():
    txn = _txn("Rent Payment to Landlord", debit=12000)
    assert classify_transaction(txn) == TransactionCategory.OTHER


def test_count_salary_months_counts_distinct_months():
    txns = [
        _txn("Salary Credit", credit=45000, day=1),
        _txn("Salary Credit", credit=45000, day=1),
    ]
    txns[0].category = TransactionCategory.SALARY_CREDIT
    txns[1].category = TransactionCategory.SALARY_CREDIT
    txns[1].txn_date = date(2026, 2, 1)
    assert count_salary_months(txns) == 2
