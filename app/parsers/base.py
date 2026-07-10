from __future__ import annotations

import re
from datetime import date, datetime

from app.models import Transaction

# Bank statement exports use wildly inconsistent headers for the same column;
# these aliases cover the common Indian bank formats (HDFC, ICICI, SBI, Axis, Kotak).
_COLUMN_ALIASES: dict[str, list[str]] = {
    "date": ["date", "txn date", "transaction date", "value date", "posting date"],
    "description": ["description", "narration", "particulars", "transaction remarks", "remarks"],
    "debit": ["debit", "withdrawal", "withdrawal amt", "withdrawal amount", "debit amount", "dr"],
    "credit": ["credit", "deposit", "deposit amt", "deposit amount", "credit amount", "cr"],
    "balance": ["balance", "closing balance", "running balance", "balance amount"],
}

_DATE_FORMATS = [
    "%d/%m/%Y",
    "%d-%m-%Y",
    "%d/%m/%y",
    "%d-%m-%y",
    "%Y-%m-%d",
    "%d %b %Y",
    "%d-%b-%Y",
    "%d %b %y",
    "%d-%b-%y",
    "%m/%d/%Y",
]

# Word-position-reconstructed PDF cells can end up with a second column's text
# bleeding in after the real date (e.g. two adjacent narrow date columns whose
# text is wider than the gap between them) - match only a leading date token
# rather than requiring the whole cell to be exactly one date.
_DATE_TOKEN = re.compile(r"\d{1,2}[\s/-][A-Za-z]{3,9}[\s/-]\d{2,4}|\d{4}-\d{1,2}-\d{1,2}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4}")


class StatementParseError(ValueError):
    pass


def _normalize_header(cell: str) -> str:
    return re.sub(r"\s+", " ", cell.strip().lower())


def map_headers(header_row: list[str]) -> dict[str, int]:
    """Map canonical column name -> index in header_row, based on alias matching."""
    normalized = [_normalize_header(h) for h in header_row]
    column_index: dict[str, int] = {}

    for canonical, aliases in _COLUMN_ALIASES.items():
        for idx, cell in enumerate(normalized):
            if cell in aliases:
                column_index[canonical] = idx
                break

    missing = {"date", "description"} - column_index.keys()
    if missing:
        raise StatementParseError(
            f"could not identify required column(s) {sorted(missing)} in header {header_row!r}"
        )
    if "debit" not in column_index and "credit" not in column_index:
        raise StatementParseError(f"could not identify a debit or credit column in header {header_row!r}")

    return column_index


def parse_amount(raw: str | None) -> float:
    if raw is None:
        return 0.0
    cleaned = re.sub(r"[^\d.\-]", "", raw.strip())
    if not cleaned or cleaned in {"-", "."}:
        return 0.0
    try:
        return float(cleaned)
    except ValueError:
        return 0.0


def parse_date(raw: str) -> date:
    raw = raw.strip()
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(raw, fmt).date()
        except ValueError:
            continue

    match = _DATE_TOKEN.match(raw)
    if match:
        token = match.group(0)
        for fmt in _DATE_FORMATS:
            try:
                return datetime.strptime(token, fmt).date()
            except ValueError:
                continue
    raise StatementParseError(f"unrecognized date format: {raw!r}")


def rows_to_transactions(header_row: list[str], data_rows: list[list[str]]) -> list[Transaction]:
    column_index = map_headers(header_row)
    transactions: list[Transaction] = []
    last_date: date | None = None

    for row in data_rows:
        if len(row) < len(header_row):
            continue

        description = row[column_index["description"]].strip()
        debit = parse_amount(row[column_index["debit"]]) if "debit" in column_index else 0.0
        credit = parse_amount(row[column_index["credit"]]) if "credit" in column_index else 0.0
        balance_cell = row[column_index["balance"]].strip() if "balance" in column_index else ""
        balance = parse_amount(balance_cell) if balance_cell else None

        # A row that carries no amount and no balance isn't a new transaction - it's a
        # wrapped continuation line of the previous transaction's narration (common when
        # a statement has no visible per-row grid, e.g. some PDF exports).
        if debit == 0.0 and credit == 0.0 and balance is None:
            if transactions and description:
                transactions[-1].description = f"{transactions[-1].description} {description}".strip()
            continue

        # Some statements only print the date on the first transaction of a day and
        # leave it blank on subsequent same-day rows; carry the last seen date forward.
        date_cell = row[column_index["date"]].strip()
        if date_cell:
            try:
                txn_date = parse_date(date_cell)
            except StatementParseError:
                continue
            last_date = txn_date
        elif last_date is not None:
            txn_date = last_date
        else:
            continue

        transactions.append(
            Transaction(
                txn_date=txn_date,
                description=description,
                debit=debit,
                credit=credit,
                balance=balance,
            )
        )

    if not transactions:
        raise StatementParseError("no valid transaction rows found in statement")

    return transactions
