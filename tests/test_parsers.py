from datetime import date
from pathlib import Path

import pytest

from app.parsers.base import StatementParseError, map_headers, parse_amount, parse_date
from app.parsers.csv_parser import parse_csv_statement

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "sample_statement.csv"


def test_parse_amount_handles_commas_and_currency_symbols():
    assert parse_amount("1,23,456.50") == 123456.50
    assert parse_amount("₹5,000") == 5000.0
    assert parse_amount("") == 0.0
    assert parse_amount(None) == 0.0


def test_parse_date_supports_multiple_formats():
    assert parse_date("01/03/2026") == date(2026, 3, 1)
    assert parse_date("2026-03-01") == date(2026, 3, 1)
    assert parse_date("01-Mar-2026") == date(2026, 3, 1)


def test_parse_date_rejects_garbage():
    with pytest.raises(StatementParseError):
        parse_date("not a date")


def test_map_headers_identifies_columns_case_insensitively():
    header = ["Date", "Narration", "Withdrawal Amt", "Deposit Amt", "Balance"]
    mapping = map_headers(header)
    assert mapping == {"date": 0, "description": 1, "debit": 2, "credit": 3, "balance": 4}


def test_map_headers_raises_when_no_amount_column():
    with pytest.raises(StatementParseError):
        map_headers(["Date", "Narration"])


def test_parse_csv_statement_end_to_end():
    raw_bytes = FIXTURE_PATH.read_bytes()
    transactions = parse_csv_statement(raw_bytes)

    assert len(transactions) == 16
    first = transactions[0]
    assert first.txn_date == date(2026, 1, 1)
    assert first.credit == 45000
    assert first.debit == 0
    assert first.balance == 95000
