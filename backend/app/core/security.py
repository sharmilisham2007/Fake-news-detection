"""Password hashing (Argon2id), JWT access tokens, and opaque token utilities."""

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import secrets
from typing import Any, Dict, Optional

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, InvalidHashError

from app.core.config import settings

_ph = PasswordHasher(time_cost=2, memory_cost=65536, parallelism=2)

# Compact common-password blocklist (FR-AUTH-03); extend with SecLists in production.
COMMON_PASSWORDS = {
    "password", "password1", "password123", "12345678", "123456789",
    "1234567890", "qwerty123", "qwertyui", "admin123", "letmein1",
    "welcome1", "iloveyou", "monkey123", "dragon12", "football",
    "sunshine", "baseball", "princess", "abc12345", "trustno1",
    "passw0rd", "shadow12", "superman", "michael1", "ninja123",
    "tamilnadu", "chennai1", "india123", "fakenews", "changeme",
}


def validate_password_strength(password: str) -> Optional[str]:
    """Return an error message if password fails policy, else None."""
    if len(password) < 8:
        return "Password must be at least 8 characters long."
    if len(password) > 128:
        return "Password must not exceed 128 characters."
    if password.lower() in COMMON_PASSWORDS:
        return "This password is too common. Please choose a more unique password."
    return None


def hash_password(password: str) -> str:
    return _ph.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _ph.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError, ValueError):
        return False


def password_needs_rehash(password_hash: str) -> bool:
    try:
        return _ph.check_needs_rehash(password_hash)
    except Exception:
        return False


def create_access_token(user_id: str, role: str, email: str) -> str:
    now = datetime.now(timezone.utc)
    payload: Dict[str, Any] = {
        "sub": user_id,
        "role": role,
        "email": email,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)).timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> Dict[str, Any]:
    payload = jwt.decode(
        token,
        settings.JWT_SECRET_KEY,
        algorithms=[settings.JWT_ALGORITHM],
        options={"require": ["sub", "exp", "type"]},
    )
    if payload.get("type") != "access":
        raise jwt.InvalidTokenError("Invalid token type")
    return payload


def generate_opaque_token(prefix: str = "") -> str:
    raw = secrets.token_urlsafe(32)
    return f"{prefix}{raw}"


def hash_token(raw_token: str) -> str:
    """SHA-256 hex digest for storing refresh, reset, verify, share, and guest tokens."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def constant_time_equals(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))
