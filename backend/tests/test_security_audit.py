"""Defensive security audit tests verifying SRS Section 11 controls locally."""

from datetime import datetime, timezone
from types import SimpleNamespace
import uuid

from fastapi.testclient import TestClient
import jwt
import pytest

from app.core.config import settings
from app.core.exceptions import AppError
from app.core.security import decode_access_token
from app.main import app
from app.services.content_extractor import extract_from_upload
from app.services.pdf_service import build_report_html
from app.services.ssrf_guard import validate_public_url

client = TestClient(app)


# -----------------------------------------------------------------------------
# 1. SSRF Protection (SEC-02, SEC-03)
# -----------------------------------------------------------------------------
@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/",
        "http://127.0.0.1:8080/internal",
        "http://[::1]/",
        "http://localhost/admin",
        "http://169.254.169.254/latest/meta-data/",
        "http://metadata.google.internal/computeMetadata/v1/",
        "http://10.0.0.5/",
        "http://172.16.0.1/",
        "http://192.168.0.1/",
        "http://0.0.0.0/",
        "file:///etc/passwd",
        "gopher://127.0.0.1:6379/_INFO",
        "javascript:alert(1)",
        "http://admin:secret@example.com/",
    ],
)
def test_ssrf_blocks_restricted_targets(url: str):
    with pytest.raises(AppError) as exc:
        validate_public_url(url)
    assert exc.value.code == "SSRF_BLOCKED"


# -----------------------------------------------------------------------------
# 2. File Upload Validation (SEC-04)
# -----------------------------------------------------------------------------
def test_upload_rejects_executable_and_script_extensions():
    for bad_name in ["payload.exe", "shell.php", "xss.svg", "macro.docm", "script.html"]:
        with pytest.raises(AppError) as exc:
            extract_from_upload(bad_name, b"dummy content")
        assert exc.value.code == "INVALID_FILE_TYPE"


def test_upload_rejects_spoofed_pdf_magic_bytes():
    with pytest.raises(AppError) as exc:
        extract_from_upload("fake.pdf", b"<html>not a real pdf</html>")
    assert exc.value.code == "INVALID_FILE_TYPE"


def test_upload_rejects_spoofed_docx_magic_bytes():
    with pytest.raises(AppError) as exc:
        extract_from_upload("fake.docx", b"not a zip archive")
    assert exc.value.code == "INVALID_FILE_TYPE"


def test_upload_rejects_oversized_file_413():
    oversized = b"A" * (settings.max_upload_bytes + 1)
    with pytest.raises(AppError) as exc:
        extract_from_upload("huge.txt", oversized)
    assert exc.value.status_code == 413


# -----------------------------------------------------------------------------
# 3. JWT Integrity & Protected Routes (FR-AUTH-05, FR-AUTH-10)
# -----------------------------------------------------------------------------
def test_jwt_rejects_tampered_and_wrong_type_tokens():
    forged = jwt.encode(
        {"sub": "u1", "role": "admin", "type": "access", "exp": 4102444800},
        "wrong-secret-key-for-test-only",
        algorithm="HS256",
    )
    with pytest.raises(jwt.PyJWTError):
        decode_access_token(forged)

    refresh_typed = jwt.encode(
        {"sub": "u1", "role": "user", "type": "refresh", "exp": 4102444800},
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(refresh_typed)


@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", "/api/v1/me"),
        ("GET", "/api/v1/dashboard"),
        ("GET", "/api/v1/analyses"),
        ("GET", "/api/v1/admin/users"),
        ("GET", "/api/v1/admin/sources"),
        ("GET", "/api/v1/admin/flags"),
        ("GET", "/api/v1/admin/models"),
        ("GET", "/api/v1/admin/analytics"),
        ("GET", "/api/v1/admin/audit-logs"),
    ],
)
def test_protected_endpoints_require_auth(method: str, path: str):
    res = client.request(method, path)
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "UNAUTHORIZED"


# -----------------------------------------------------------------------------
# 4. Security Headers & Error Sanitization (SEC-01, SEC-07)
# -----------------------------------------------------------------------------
def test_security_headers_present():
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.headers.get("X-Content-Type-Options") == "nosniff"
    assert res.headers.get("X-Frame-Options") == "DENY"
    assert res.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    assert res.headers.get("X-Request-ID", "").startswith("req_")


def test_malformed_uuid_returns_clean_422_without_traceback():
    res = client.get("/api/v1/analyses/not-a-uuid")
    assert res.status_code == 422
    body = res.json()
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert "Traceback" not in res.text


# -----------------------------------------------------------------------------
# 5. XSS Escaping in PDF HTML Renderer (SEC-07, SEC-10)
# -----------------------------------------------------------------------------
def test_pdf_html_escapes_untrusted_script_payloads():
    xss_payload = '<script>alert("xss")</script><img src=x onerror=alert(1)>'
    fake_ev = SimpleNamespace(
        source_name=xss_payload,
        source_category="news",
        url=f"https://example.com/?q={xss_payload}",
        excerpt=xss_payload,
        stance="unrelated",
        is_mock=False,
    )
    fake_claim = SimpleNamespace(
        claim_text=xss_payload,
        status="unverified",
        evidence_items=[fake_ev],
    )
    fake_sub = SimpleNamespace(title=xss_payload, publisher=xss_payload, language="en")
    fake_analysis = SimpleNamespace(
        id=uuid.uuid4(),
        submission=fake_sub,
        verdict="unverified",
        confidence=40.0,
        explanation=xss_payload,
        claims=[fake_claim],
        created_at=datetime.now(timezone.utc),
        completed_at=datetime.now(timezone.utc),
    )
    html_out = build_report_html(fake_analysis)
    assert "<script>" not in html_out
    assert "&lt;script&gt;" in html_out
    assert "onerror=alert(1)" not in html_out or "&lt;img" in html_out
