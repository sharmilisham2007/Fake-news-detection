"""Unit tests for password policy, Argon2id, JWT, and SSRF protection (TC-02, TC-08, TC-09)."""

import pytest

from app.core.exceptions import AppError
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    validate_password_strength,
    verify_password,
)
from app.services.ssrf_guard import validate_public_url


def test_weak_and_common_passwords_rejected():
    assert validate_password_strength("short") is not None
    assert validate_password_strength("password123") is not None
    assert validate_password_strength("admin123") is not None
    assert validate_password_strength("StrongCivicNews!2026") is None


def test_argon2_hash_and_verify():
    pw = "StrongCivicNews!2026"
    h = hash_password(pw)
    assert h.startswith("$argon2")
    assert verify_password(pw, h) is True
    assert verify_password("WrongPassword!2026", h) is False


def test_jwt_roundtrip():
    token = create_access_token("user-123", "user", "reader@example.com")
    payload = decode_access_token(token)
    assert payload["sub"] == "user-123"
    assert payload["role"] == "user"
    assert payload["type"] == "access"


@pytest.mark.parametrize(
    "bad_url",
    [
        "http://127.0.0.1/admin",
        "http://localhost:8000/api/v1/health",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.1/internal",
        "http://192.168.1.5/router",
        "file:///etc/passwd",
        "ftp://example.com/file.txt",
        "http://user:pass@example.com/",
    ],
)
def test_ssrf_blocks_unsafe_urls(bad_url: str):
    with pytest.raises(AppError) as exc_info:
        validate_public_url(bad_url)
    assert exc_info.value.code == "SSRF_BLOCKED"
