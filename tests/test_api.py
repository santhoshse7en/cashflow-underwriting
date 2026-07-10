from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "sample_statement.csv"

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_analyze_statement_csv():
    with FIXTURE_PATH.open("rb") as fh:
        response = client.post(
            "/statements/analyze",
            files={"file": ("sample_statement.csv", fh, "text/csv")},
        )

    assert response.status_code == 200
    body = response.json()
    assert body["salary_months_detected"] == 3
    assert body["bounce_count"] == 1
    assert body["risk_band"] in {"low", "medium", "high"}
    assert "cash_flow_score" in body


def test_analyze_statement_rejects_unsupported_file_type():
    response = client.post(
        "/statements/analyze",
        files={"file": ("statement.txt", b"not a real statement", "text/plain")},
    )
    assert response.status_code == 400
