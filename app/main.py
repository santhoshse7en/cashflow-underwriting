from __future__ import annotations

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.responses import JSONResponse

from app.models import AnalysisResult
from app.parsers import parse_csv_statement, parse_pdf_statement
from app.parsers.base import StatementParseError
from app.scoring import analyze_transactions

app = FastAPI(
    title="Cashflow Underwriting Service",
    description="Bank statement analysis and cash-flow based credit scoring for underwriting.",
    version="0.1.0",
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/statements/analyze", response_model=AnalysisResult)
async def analyze_statement(file: UploadFile) -> AnalysisResult | JSONResponse:
    filename = (file.filename or "").lower()
    raw_bytes = await file.read()

    try:
        if filename.endswith(".csv"):
            transactions = parse_csv_statement(raw_bytes)
        elif filename.endswith(".pdf"):
            transactions = parse_pdf_statement(raw_bytes)
        else:
            raise HTTPException(status_code=400, detail="unsupported file type: expected .csv or .pdf")
    except StatementParseError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    try:
        return analyze_transactions(transactions)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
