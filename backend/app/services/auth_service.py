"""Authentication business logic: Argon2id, rotating refresh, lockout, password reset."""

from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple
import uuid

from fastapi import status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import AppError
from app.core.security import (
    create_access_token,
    generate_opaque_token,
    hash_password,
    hash_token,
    password_needs_rehash,
    validate_password_strength,
    verify_password,
)
from app.db.models import RefreshToken, User, VerificationToken
from app.services.audit_service import record_audit
from app.services.email_service import send_password_reset_email, send_verification_email


async def register_user(
    db: AsyncSession,
    name: str,
    email: str,
    password: str,
    ip_address: Optional[str] = None,
) -> User:
    email_norm = email.strip().lower()
    pw_err = validate_password_strength(password)
    if pw_err:
        raise AppError(status.HTTP_422_UNPROCESSABLE_ENTITY, "WEAK_PASSWORD", pw_err)

    existing = await db.execute(select(User).where(User.email == email_norm))
    if existing.scalar_one_or_none() is not None:
        raise AppError(
            status.HTTP_409_CONFLICT,
            "EMAIL_EXISTS",
            "An account with this email address already exists.",
        )

    user = User(
        name=name.strip(),
        email=email_norm,
        password_hash=hash_password(password),
        role="user",
        status="active",
        email_verified=False,
    )
    db.add(user)
    await db.flush()

    raw_verify = generate_opaque_token("ev_")
    db.add(
        VerificationToken(
            user_id=user.id,
            purpose="email_verify",
            token_hash=hash_token(raw_verify),
            expires_at=datetime.now(timezone.utc) + timedelta(hours=settings.EMAIL_VERIFY_EXPIRE_HOURS),
        )
    )
    await record_audit(db, "auth.register", actor_id=user.id, target_type="user", target_id=str(user.id), ip_address=ip_address)
    await db.commit()
    await db.refresh(user)

    send_verification_email(user.email, raw_verify)
    return user


async def verify_email(db: AsyncSession, raw_token: str) -> None:
    now = datetime.now(timezone.utc)
    result = await db.execute(
        select(VerificationToken).where(
            VerificationToken.token_hash == hash_token(raw_token),
            VerificationToken.purpose == "email_verify",
        )
    )
    tok = result.scalar_one_or_none()
    if tok is None or tok.used_at is not None or tok.expires_at < now:
        raise AppError(status.HTTP_400_BAD_REQUEST, "INVALID_TOKEN", "Verification link is invalid or has expired.")

    tok.used_at = now
    await db.execute(update(User).where(User.id == tok.user_id).values(email_verified=True))
    await db.commit()


async def authenticate_user(
    db: AsyncSession,
    email: str,
    password: str,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> Tuple[User, str, str]:
    now = datetime.now(timezone.utc)
    email_norm = email.strip().lower()
    result = await db.execute(select(User).where(User.email == email_norm))
    user = result.scalar_one_or_none()

    if user is None:
        raise AppError(status.HTTP_401_UNAUTHORIZED, "INVALID_CREDENTIALS", "Invalid email or password.")

    if user.locked_until and user.locked_until > now:
        remaining = int((user.locked_until - now).total_seconds() // 60) + 1
        raise AppError(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "ACCOUNT_LOCKED",
            f"Too many failed login attempts. Try again in {remaining} minute(s).",
        )

    if not verify_password(password, user.password_hash):
        user.failed_login_count += 1
        if user.failed_login_count >= settings.MAX_FAILED_LOGINS:
            user.locked_until = now + timedelta(minutes=settings.LOGIN_LOCKOUT_MINUTES)
            await record_audit(
                db, "auth.lockout", actor_id=user.id, target_type="user", target_id=str(user.id), ip_address=ip_address
            )
        await db.commit()
        raise AppError(status.HTTP_401_UNAUTHORIZED, "INVALID_CREDENTIALS", "Invalid email or password.")

    if user.status != "active":
        raise AppError(status.HTTP_403_FORBIDDEN, "ACCOUNT_SUSPENDED", "Your account has been suspended. Contact an administrator.")

    user.failed_login_count = 0
    user.locked_until = None
    if password_needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)

    access_token = create_access_token(str(user.id), user.role, user.email)
    raw_refresh = generate_opaque_token("rt_")
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hash_token(raw_refresh),
            family_id=uuid.uuid4(),
            expires_at=now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
            ip_address=ip_address,
            user_agent=(user_agent or "")[:255] or None,
        )
    )
    await record_audit(db, "auth.login", actor_id=user.id, target_type="user", target_id=str(user.id), ip_address=ip_address)
    await db.commit()
    return user, access_token, raw_refresh


async def rotate_refresh_token(
    db: AsyncSession,
    raw_refresh: str,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> Tuple[User, str, str]:
    now = datetime.now(timezone.utc)
    result = await db.execute(select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw_refresh)))
    existing = result.scalar_one_or_none()

    if existing is None or existing.expires_at < now:
        raise AppError(status.HTTP_401_UNAUTHORIZED, "INVALID_REFRESH_TOKEN", "Session expired. Please sign in again.")

    if existing.revoked:
        # Token reuse detected: revoke the entire token family as a compromise precaution
        await db.execute(
            update(RefreshToken).where(RefreshToken.family_id == existing.family_id).values(revoked=True)
        )
        await record_audit(
            db, "auth.refresh_reuse_detected", actor_id=existing.user_id, target_type="token_family",
            target_id=str(existing.family_id), ip_address=ip_address,
        )
        await db.commit()
        raise AppError(status.HTTP_401_UNAUTHORIZED, "TOKEN_REUSED", "Session revoked for security. Please sign in again.")

    user = (await db.execute(select(User).where(User.id == existing.user_id))).scalar_one_or_none()
    if user is None or user.status != "active":
        raise AppError(status.HTTP_401_UNAUTHORIZED, "UNAUTHORIZED", "Account unavailable.")

    new_raw = generate_opaque_token("rt_")
    new_token = RefreshToken(
        user_id=user.id,
        token_hash=hash_token(new_raw),
        family_id=existing.family_id,
        expires_at=now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        ip_address=ip_address,
        user_agent=(user_agent or "")[:255] or None,
    )
    db.add(new_token)
    await db.flush()

    existing.revoked = True
    existing.replaced_by_id = new_token.id

    access_token = create_access_token(str(user.id), user.role, user.email)
    await db.commit()
    return user, access_token, new_raw


async def revoke_refresh_token(db: AsyncSession, raw_refresh: Optional[str]) -> None:
    if not raw_refresh:
        return
    await db.execute(
        update(RefreshToken).where(RefreshToken.token_hash == hash_token(raw_refresh)).values(revoked=True)
    )
    await db.commit()


async def request_password_reset(db: AsyncSession, email: str) -> None:
    email_norm = email.strip().lower()
    user = (await db.execute(select(User).where(User.email == email_norm))).scalar_one_or_none()
    if user is None:
        return  # Silent return prevents email enumeration (UC-04)

    raw_reset = generate_opaque_token("pr_")
    db.add(
        VerificationToken(
            user_id=user.id,
            purpose="password_reset",
            token_hash=hash_token(raw_reset),
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=settings.PASSWORD_RESET_EXPIRE_MINUTES),
        )
    )
    await db.commit()
    send_password_reset_email(user.email, raw_reset)


async def reset_password(db: AsyncSession, raw_token: str, new_password: str, ip_address: Optional[str] = None) -> None:
    pw_err = validate_password_strength(new_password)
    if pw_err:
        raise AppError(status.HTTP_422_UNPROCESSABLE_ENTITY, "WEAK_PASSWORD", pw_err)

    now = datetime.now(timezone.utc)
    tok = (
        await db.execute(
            select(VerificationToken).where(
                VerificationToken.token_hash == hash_token(raw_token),
                VerificationToken.purpose == "password_reset",
            )
        )
    ).scalar_one_or_none()

    if tok is None or tok.used_at is not None or tok.expires_at < now:
        raise AppError(status.HTTP_400_BAD_REQUEST, "INVALID_TOKEN", "Password reset link is invalid or has expired.")

    tok.used_at = now
    await db.execute(
        update(User).where(User.id == tok.user_id).values(
            password_hash=hash_password(new_password), failed_login_count=0, locked_until=None
        )
    )
    # Revoke all existing sessions (UC-04)
    await db.execute(update(RefreshToken).where(RefreshToken.user_id == tok.user_id).values(revoked=True))
    await record_audit(db, "auth.password_reset", actor_id=tok.user_id, target_type="user", target_id=str(tok.user_id), ip_address=ip_address)
    await db.commit()
