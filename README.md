# cashflow-underwriting

Bank statement analysis and cash-flow based credit scoring, built as an underwriting
building block for NBFCs/lenders scoring thin-file or new-to-credit borrowers from
transaction history rather than bureau data alone.

## What it does

Upload a bank statement (CSV or PDF) and get back a structured, explainable
cash-flow risk assessment:

```
POST /statements/analyze
Content-Type: multipart/form-data
file: statement.csv

→ {
  "period_start": "2026-01-01",
  "period_end": "2026-03-20",
  "transaction_count": 16,
  "avg_balance": 103000.0,
  "min_balance": 69000.0,
  "max_balance": 132500.0,
  "bounce_count": 1,
  "salary_credit_count": 3,
  "salary_months_detected": 3,
  "total_emi_outflow": 24000.0,
  "cash_withdrawal_ratio": 0.229,
  "cash_flow_score": 690,
  "risk_band": "medium",
  "red_flags": ["1 bounced transaction(s) detected in the period"]
}
```

Scoring is rule-based (not a black-box model) so every score comes with reason
codes (`red_flags`) — a hard requirement for underwriting decisions that need
to be explainable to regulators and applicants.

## How it works

1. **Parse** — `app/parsers/` turns a CSV or PDF bank statement into a list of
   `Transaction` objects. Column headers are matched against a set of common
   aliases (`Narration`/`Particulars`/`Description`, `Withdrawal`/`Debit`, etc.)
   so it isn't locked to one bank's export format. PDF statements without a
   visible per-row grid (common for real bank exports) are reconstructed from
   word positions: words are clustered into lines by y-coordinate, then bucketed
   into columns by horizontal center relative to the header — validated end to
   end against a real 4-page, multi-column statement (transaction count, every
   running-balance transition, and total debits/credits all reconciled exactly).
2. **Classify** — `app/classifier.py` tags each transaction as salary credit,
   EMI outflow, bounce, cash withdrawal, or other, using keyword heuristics.
3. **Score** — `app/scoring.py` computes cash-flow signals (average/minimum
   balance, bounce frequency, salary regularity across months, cash withdrawal
   ratio) into a 300-900 score and a low/medium/high risk band, with
   human-readable red flags explaining every deduction.

## Running locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

uvicorn app.main:app --reload
# → http://127.0.0.1:8000/docs
```

## Tests

```bash
pytest
```

## Status / next steps

- PDF parsing is word-position based (see `app/parsers/pdf_parser.py`), not
  reliant on visible table grid lines. Statements with a very different column
  layout (e.g. no header row at all, or columns ordered differently) may still
  need adjustments to the column aliases in `app/parsers/base.py`.
- Scoring weights are a first-pass heuristic, not calibrated against real
  default data — treat `cash_flow_score` as a demonstration of an explainable
  scoring approach, not a production-ready model.
- Natural next additions: PII tokenization for account numbers before
  persistence, multi-statement (joint account) aggregation, and a
  bureau-data blend on top of the cash-flow signal.
