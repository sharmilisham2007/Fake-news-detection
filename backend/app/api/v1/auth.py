"""Authentication and profile management routes (/auth/* and /me)."""

from fastapi import APIRouter, Cookie, Depends, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_client_ip, get_current_user
from app.core.config import settings
from app.core.exceptions import AppError
from app.core.rate_limit import enforce_rate_limit
from app.db.models import User
from app.db.session import get_db
from app.schemas.auth import (
    AuthResponse,
    ForgotPasswordRequest,
    LoginRequest,
    MessageResponse,
    RefreshRequest,
    RegisterRequest,
    ResetPasswordRequest,
    UpdateProfileRequest,
    UserPublic,
    VerifyEmailRequest,
)
from app.services import auth_service
from app.services.audit_service import record_audit

router = APIRouter(tags=["Authentication"])


def _set_refresh_cookie(response: Response, raw_refresh: str) -> None:
    response.set_cookie(
        key=settings.REFRESH_COOKIE_NAME,
        value=raw_refresh,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path=f"{settings.API_V1_PREFIX}/auth",
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(key=settings.REFRESH_COOKIE_NAME, path=f"{settings.API_V1_PREFIX}/auth")


@router.post("/auth/register", response_model=MessageResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, request: Request, db: AsyncSession = Depends(get_db)):
    ip = get_client_ip(request)
    await enforce_rate_limit(f"register:{ip}", limit=10, window_seconds=3600)
    await auth_service.register_user(db, payload.name, payload.email, payload.password, ip_address=ip)
    return MessageResponse(message="Account created. Please check your email for the verification link.")


@router.post("/auth/verify-email", response_model=MessageResponse)
async def verify_email(payload: VerifyEmailRequest, db: AsyncSession = Depends(get_db)):
    await auth_service.verify_email(db, payload.token)
    return MessageResponse(message="Email verified successfully. You can now sign in.")


@router.post("/auth/login", response_model=AuthResponse)
async def login(payload: LoginRequest, request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    ip = get_client_ip(request)
    await enforce_rate_limit(f"login:{ip}", limit=20, window_seconds=300)
    user, access_token, raw_refresh = await auth_service.authenticate_user(
        db,
        payload.email,
        payload.password,
        ip_address=ip,
        user_agent=request.headers.get("user-agent"),
    )
    _set_refresh_cookie(response, raw_refresh)
    return AuthResponse(
        access_token=access_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserPublic.model_validate(user),
    )


@router.post("/auth/refresh", response_model=AuthResponse)
async def refresh(
    request: Request,
    response: Response,
    payload: RefreshRequest = RefreshRequest(),
    cookie_token: str | None = Cookie(default=None, alias=settings.REFRESH_COOKIE_NAME),
    db: AsyncSession = Depends(get_db),
):
    raw_refresh = cookie_token or payload.refresh_token
    if not raw_refresh:
        raise AppError(status.HTTP_401_UNAUTHORIZED, "UNAUTHORIZED", "Refresh token missing.")
    user, access_token, new_refresh = await auth_service.rotate_refresh_token(
        db,
        raw_refresh,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    _set_refresh_cookie(response, new_refresh)
    return AuthResponse(
        access_token=access_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserPublic.model_validate(user),
    )


@router.post("/auth/logout", response_model=MessageResponse)
async def logout(
    response: Response,
    cookie_token: str | None = Cookie(default=None, alias=settings.REFRESH_COOKIE_NAME),
    db: AsyncSession = Depends(get_db),
):
    await auth_service.revoke_refresh_token(db, cookie_token)
    _clear_refresh_cookie(response)
    return MessageResponse(message="Signed out successfully.")


@router.post("/auth/forgot-password", response_model=MessageResponse)
async def forgot_password(payload: ForgotPasswordRequest, request: Request, db: AsyncSession = Depends(get_db)):
    ip = get_client_ip(request)
    await enforce_rate_limit(f"forgot:{ip}", limit=5, window_seconds=900)
    await auth_service.request_password_reset(db, payload.email)
    # Identical response regardless of account existence (UC-04)
    return MessageResponse(message="If an account matches that email, a password reset link has been sent.")


@router.post("/auth/reset-password", response_model=MessageResponse)
async def reset_password(payload: ResetPasswordRequest, request: Request, db: AsyncSession = Depends(get_db)):
    await auth_service.reset_password(db, payload.token, payload.new_password, ip_address=get_client_ip(request))
    return MessageResponse(message="Password updated and existing sessions revoked. Please sign in again.")


@router.get("/me", response_model=UserPublic)
async def get_profile(user: User = Depends(get_current_user)):
    return UserPublic.model_validate(user)


@router.patch("/me", response_model=UserPublic)
async def update_profile(
    payload: UpdateProfileRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if payload.name is not None:
        user.name = payload.name.strip()
    if payload.preferred_language is not None:
        user.preferred_language = payload.preferred_language
    await db.commit()
    await db.refresh(user)
    return UserPublic.model_validate(user)


@router.delete("/me", response_model=MessageResponse)
async def delete_account(
    request: Request,
    response: Response,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await record_audit(
        db, "auth.account_deleted", actor_id=user.id, target_type="user", target_id=str(user.id),
        ip_address=get_client_ip(request),
    )
    await db.delete(user)
    await db.commit()
    _clear_refresh_cookie(response)
    return MessageResponse(message="Your account and associated analyses have been permanently deleted.")
