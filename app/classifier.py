from __future__ import annotations

import re
from collections import defaultdict

from app.models import Transaction, TransactionCategory

_SALARY_KEYWORDS = re.compile(r"\b(salary|sal\s*cr|payroll|wages)\b", re.IGNORECASE)
_EMI_KEYWORDS = re.compile(r"\b(emi|loan\s*(inst|installment|repay)|installment)\b", re.IGNORECASE)
_BOUNCE_KEYWORDS = re.compile(
    r"\b(return(ed)?|insufficient\s*fund|ach\s*return|ecs\s*return|cheque\s*bounce|chq\s*bounce|"
    r"dishonou?r(ed)?)\b",
    re.IGNORECASE,
)
_CASH_WITHDRAWAL_KEYWORDS = re.compile(r"\b(atm|cash\s*wdl|cash\s*withdrawal|self\s*cheque)\b", re.IGNORECASE)

# A credit below this amount is unlikely to be a real salary deposit, just a
# keyword collision (e.g. a narration mentioning "salary advance" for a small sum).
_MIN_SALARY_AMOUNT = 5000.0


def classify_transaction(txn: Transaction) -> TransactionCategory:
    desc = txn.description

    if _BOUNCE_KEYWORDS.search(desc):
        return TransactionCategory.BOUNCE

    if txn.credit > 0 and _SALARY_KEYWORDS.search(desc) and txn.credit >= _MIN_SALARY_AMOUNT:
        return TransactionCategory.SALARY_CREDIT

    if txn.debit > 0 and _EMI_KEYWORDS.search(desc):
        return TransactionCategory.EMI_OUTFLOW

    if txn.debit > 0 and _CASH_WITHDRAWAL_KEYWORDS.search(desc):
        return TransactionCategory.CASH_WITHDRAWAL

    return TransactionCategory.OTHER


def classify_transactions(transactions: list[Transaction]) -> list[Transaction]:
    for txn in transactions:
        txn.category = classify_transaction(txn)
    return transactions


def count_salary_months(transactions: list[Transaction]) -> int:
    """Number of distinct calendar months containing at least one salary credit."""
    months: set[tuple[int, int]] = set()
    for txn in transactions:
        if txn.category == TransactionCategory.SALARY_CREDIT:
            months.add((txn.txn_date.year, txn.txn_date.month))
    return len(months)


def group_by_category(transactions: list[Transaction]) -> dict[TransactionCategory, list[Transaction]]:
    grouped: dict[TransactionCategory, list[Transaction]] = defaultdict(list)
    for txn in transactions:
        grouped[txn.category].append(txn)
    return grouped
