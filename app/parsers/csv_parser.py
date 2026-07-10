from __future__ import annotations

import csv
import io

from app.models import Transaction
from app.parsers.base import StatementParseError, rows_to_transactions


def parse_csv_statement(raw_bytes: bytes) -> list[Transaction]:
    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw_bytes.decode("latin-1")

    reader = list(csv.reader(io.StringIO(text)))
    rows = [row for row in reader if any(cell.strip() for cell in row)]
    if len(rows) < 2:
        raise StatementParseError("CSV statement has no data rows")

    header_row, *data_rows = rows
    return rows_to_transactions(header_row, data_rows)
