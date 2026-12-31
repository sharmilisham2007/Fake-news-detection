"""Schema validation tests (TC-06) and FastAPI health route check."""

from fastapi.testclient import TestClient
from pydantic import ValidationError
import pytest

from app.main import app
from app.schemas.analysis import AnalysisCreateRequest


def test_short_headline_rejected():
    with pytest.raises(ValidationError):
        AnalysisCreateRequest(input_type="headline", content="Short")


def test_valid_headline_accepted():
    req = AnalysisCreateRequest(input_type="headline", content="Valid sample news headline for testing")
    assert req.input_type == "headline"


def test_invalid_url_scheme_rejected():
    with pytest.raises(ValidationError):
        AnalysisCreateRequest(input_type="url", content="ftp://example.com/news")


def test_health_endpoint():
    client = TestClient(app)
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"
