from __future__ import annotations

import bisect
import io

import pdfplumber

from app.models import Transaction
from app.parsers.base import _COLUMN_ALIASES, StatementParseError, rows_to_transactions

_LINE_Y_TOLERANCE = 3.0
_STOP_PHRASES = ("reward points statement",)


def _normalize_word(text: str) -> str:
    return text.strip().lower().rstrip(":")


def _is_stop_line(line_text: str) -> bool:
    # "total" only signals the closing summary row when it's the row's own label
    # (its first word) - matching it anywhere would false-positive on narration
    # text that happens to contain the word.
    if line_text.split(" ", 1)[0] == "total":
        return True
    return any(phrase in line_text for phrase in _STOP_PHRASES)


def _cluster_into_lines(words: list[dict]) -> list[list[dict]]:
    """Group words into visual lines by y-position; PDFs with no row grid still
    place each transaction's words at a consistent 'top' coordinate per line."""
    lines: list[list[dict]] = []
    current: list[dict] = []
    current_top: float | None = None

    for word in sorted(words, key=lambda w: (w["top"], w["x0"])):
        if current_top is None or abs(word["top"] - current_top) <= _LINE_Y_TOLERANCE:
            current.append(word)
            current_top = current_top if current_top is not None else word["top"]
        else:
            lines.append(current)
            current = [word]
            current_top = word["top"]
    if current:
        lines.append(current)

    for line in lines:
        line.sort(key=lambda w: w["x0"])
    return lines


def _center(word: dict) -> float:
    return (word["x0"] + word["x1"]) / 2


def _detect_header(line: list[dict]) -> list[tuple[float, str]] | None:
    """If this line's words look like the transaction table header, return
    [(center_x, canonical_column_name), ...] sorted left to right; else None."""
    matches: dict[str, float] = {}
    for word in line:
        normalized = _normalize_word(word["text"])
        for canonical, aliases in _COLUMN_ALIASES.items():
            if normalized in aliases and canonical not in matches:
                matches[canonical] = _center(word)

    if "description" not in matches or not ({"debit", "credit", "balance"} & matches.keys()):
        return None

    return sorted(((cx, canonical) for canonical, cx in matches.items()), key=lambda pair: pair[0])


def _bucket_line(line: list[dict], columns: list[str], midpoints: list[float]) -> list[str]:
    # Bucket by each word's horizontal center rather than its left or right edge:
    # a pure left-edge (x0) rule misreads short, right-aligned amounts in narrow
    # numeric columns as belonging to the next column; a pure right-edge (x1) rule
    # misreads long, unbroken description tokens (reference numbers, UPI ids) the
    # same way. The center is stable against both failure modes.
    buckets: list[list[str]] = [[] for _ in columns]
    for word in line:
        col_idx = bisect.bisect_right(midpoints, _center(word))
        buckets[col_idx].append(word["text"])
    return [" ".join(cell_words) for cell_words in buckets]


def parse_pdf_statement(raw_bytes: bytes) -> list[Transaction]:
    header_row: list[str] | None = None
    midpoints: list[float] = []
    data_rows: list[list[str]] = []
    finished = False

    with pdfplumber.open(io.BytesIO(raw_bytes)) as pdf:
        for page in pdf.pages:
            if finished:
                break

            words = page.extract_words()

            for line in _cluster_into_lines(words):
                line_text = " ".join(_normalize_word(w["text"]) for w in line)
                if _is_stop_line(line_text):
                    finished = True
                    break

                header_match = _detect_header(line)
                if header_match is not None:
                    header_row = [name for _, name in header_match]
                    boundaries = [cx for cx, _ in header_match]
                    midpoints = [(boundaries[i] + boundaries[i + 1]) / 2 for i in range(len(boundaries) - 1)]
                    continue

                if header_row is not None:
                    data_rows.append(_bucket_line(line, header_row, midpoints))

    if header_row is None:
        raise StatementParseError("no recognizable transaction table found in PDF statement")

    return rows_to_transactions(header_row, data_rows)
