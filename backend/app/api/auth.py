<<<<<<< HEAD

import logging
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Annotated

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import (
    create_access_token,
    create_password_reset_otp,
    create_refresh_token,
    create_verification_token,
    hash_password,
    hash_password_reset_otp,
    hash_refresh_token,
    hash_verification_token,
    password_reset_expiry,
    refresh_expiry,
    verification_expiry,
    verify_password,
)
from app.core.settings import get_settings
from app.models.auth_session import AuthSession
from app.models.email_verification import EmailVerificationToken
from app.models.password_reset import PasswordResetOTP
from app.models.user import User
from app.schemas.auth import (
    ForgotPasswordRequest,
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    RegisterResponse,
    ResendVerificationRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserResponse,
    VerifyEmailRequest,
    VerifyEmailResponse,
    VerifyResetOTPRequest,
    VerifyResetOTPResponse,
)
from app.services.email_service import (
    send_password_reset_otp_email,
    send_verification_email,
)

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])
logger = logging.getLogger(__name__)
settings = get_settings()
DbDep = Annotated[Session, Depends(get_db)]

_RESEND_GENERIC_MESSAGE = (
    "If an unverified account exists for that email, a verification link has been sent."
)
_FORGOT_PASSWORD_GENERIC_MESSAGE = (
    "If an account exists for that email, a 6-digit reset code has been sent."
)
_INVALID_OTP_MESSAGE = "Invalid or expired reset code. Please request a new code."


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def _create_and_send_verification(db: Session, user: User) -> bool:
    """Create a fresh verification token (invalidating prior unused ones) and email it."""
    now = datetime.now(timezone.utc)
    unused_tokens = db.scalars(
        select(EmailVerificationToken).where(
            EmailVerificationToken.user_id == user.id,
            EmailVerificationToken.used_at.is_(None),
        )
    ).all()
    for token in unused_tokens:
        token.used_at = now

    raw_token = create_verification_token()
    record = EmailVerificationToken(
        user_id=user.id,
        token_hash=hash_verification_token(raw_token),
        expires_at=verification_expiry(),
    )
    db.add(record)
    db.commit()

    try:
        send_verification_email(user.email, raw_token)
        return True
    except RuntimeError as exc:
        logger.warning("Verification email could not be sent for %s: %s", user.email, exc)
        return False


def user_response(user: User) -> UserResponse:
    return UserResponse(
        id=str(user.id),
        email=user.email,
        role=user.role,
        is_active=user.is_active,
        is_verified=user.is_verified,
    )


def issue_session(
    response: Response,
    db: Session,
    user: User,
) -> TokenResponse:
    refresh = create_refresh_token()

    session = AuthSession(
        user_id=user.id,
        refresh_token_hash=hash_refresh_token(refresh),
        expires_at=refresh_expiry(),
    )
    db.add(session)
    db.commit()

    response.set_cookie(
        key="refresh_token",
        value=f"{session.id}.{refresh}",
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        path="/api/v1/auth",
        max_age=settings.refresh_token_days * 86400,
    )

    return TokenResponse(
        access_token=create_access_token(user.id, user.role),
        expires_in=settings.access_token_minutes * 60,
    )


@router.post("/register", response_model=RegisterResponse, status_code=201)
def register(data: RegisterRequest, db: DbDep):
    email = str(data.email).strip().lower()

    existing = db.scalar(select(User).where(User.email == email))
    if existing:
        raise HTTPException(status_code=409, detail="Unable to register this email")

    user = User(
        email=email,
        password_hash=hash_password(data.password),
        role="user",
        is_verified=False,
    )
    db.add(user)

    try:
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Unable to register this email")
    except Exception:
        db.rollback()
        raise

    email_sent = _create_and_send_verification(db, user)
    message = (
        "Account created. Please check your inbox and verify your email before signing in."
        if email_sent
        else (
            "Account created, but we could not send the verification email yet. "
            "Check RESEND_API_KEY and click Resend verification email."
        )
    )

    return RegisterResponse(
        id=str(user.id),
        email=user.email,
        role=user.role,
        is_active=user.is_active,
        is_verified=user.is_verified,
        verification_email_sent=email_sent,
        message=message,
    )


@router.post("/verify-email", response_model=VerifyEmailResponse)
def verify_email(data: VerifyEmailRequest, db: DbDep):
    token_hash = hash_verification_token(data.token.strip())
    record = db.scalar(
        select(EmailVerificationToken).where(
            EmailVerificationToken.token_hash == token_hash
        )
    )

    if record is None:
        raise HTTPException(
            status_code=400,
            detail="This verification link is invalid or has already been used.",
        )

    now = datetime.now(timezone.utc)
    if record.used_at is not None:
        raise HTTPException(
            status_code=400,
            detail="This verification link has already been used.",
        )

    if _as_utc(record.expires_at) <= now:
        raise HTTPException(
            status_code=400,
            detail="This verification link has expired. Request a new verification email.",
        )

    user = db.get(User, record.user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=400,
            detail="This account is unavailable.",
        )

    record.used_at = now
    other_tokens = db.scalars(
        select(EmailVerificationToken).where(
            EmailVerificationToken.user_id == user.id,
            EmailVerificationToken.used_at.is_(None),
            EmailVerificationToken.id != record.id,
        )
    ).all()
    for other in other_tokens:
        other.used_at = now

    if not user.is_verified:
        user.is_verified = True
        user.verified_at = now

    db.commit()

    return VerifyEmailResponse(
        verified=True,
        email=user.email,
        message="Email verified successfully. You can now sign in.",
    )


@router.post("/resend-verification", response_model=MessageResponse)
def resend_verification(data: ResendVerificationRequest, db: DbDep):
    email = str(data.email).strip().lower()
    user = db.scalar(select(User).where(User.email == email))

    if user is None or not user.is_active or user.is_verified:
        return MessageResponse(message=_RESEND_GENERIC_MESSAGE)

    cooldown_seconds = settings.email_verification_resend_cooldown_seconds
    if cooldown_seconds > 0:
        latest = db.scalar(
            select(EmailVerificationToken)
            .where(EmailVerificationToken.user_id == user.id)
            .order_by(EmailVerificationToken.created_at.desc())
        )
        if latest is not None:
            now = datetime.now(timezone.utc)
            if _as_utc(latest.created_at) + timedelta(seconds=cooldown_seconds) > now:
                return MessageResponse(message=_RESEND_GENERIC_MESSAGE)

    _create_and_send_verification(db, user)
    return MessageResponse(message=_RESEND_GENERIC_MESSAGE)


def _create_and_send_password_reset_otp(db: Session, user: User) -> bool:
    """Invalidate prior unused reset OTPs, create a fresh 6-digit OTP, and email it."""
    now = datetime.now(timezone.utc)
    unused_otps = db.scalars(
        select(PasswordResetOTP).where(
            PasswordResetOTP.user_id == user.id,
            PasswordResetOTP.used_at.is_(None),
        )
    ).all()
    for otp_row in unused_otps:
        otp_row.used_at = now

    raw_otp = create_password_reset_otp()
    record = PasswordResetOTP(
        user_id=user.id,
        otp_hash=hash_password_reset_otp(user.id, raw_otp),
        expires_at=password_reset_expiry(),
    )
    db.add(record)
    db.commit()

    try:
        send_password_reset_otp_email(user.email, raw_otp)
        return True
    except RuntimeError as exc:
        logger.warning("Password reset OTP email could not be sent for %s: %s", user.email, exc)
        return False


def _validate_reset_otp(
    db: Session,
    email: str,
    raw_otp: str,
) -> tuple[User, PasswordResetOTP]:
    """Validate an active reset OTP, tracking failed attempts to prevent brute force."""
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not user.is_active:
        raise HTTPException(status_code=400, detail=_INVALID_OTP_MESSAGE)

    record = db.scalar(
        select(PasswordResetOTP)
        .where(
            PasswordResetOTP.user_id == user.id,
            PasswordResetOTP.used_at.is_(None),
        )
        .order_by(PasswordResetOTP.created_at.desc())
    )
    if record is None:
        raise HTTPException(status_code=400, detail=_INVALID_OTP_MESSAGE)

    now = datetime.now(timezone.utc)
    if _as_utc(record.expires_at) <= now:
        record.used_at = now
        db.commit()
        raise HTTPException(
            status_code=400,
            detail="This reset code has expired. Please request a new code.",
        )

    if record.attempts >= settings.password_reset_max_attempts:
        record.used_at = now
        db.commit()
        raise HTTPException(
            status_code=429,
            detail="Too many incorrect attempts. Please request a new reset code.",
        )

    expected_hash = hash_password_reset_otp(user.id, raw_otp)
    if not secrets.compare_digest(record.otp_hash, expected_hash):
        record.attempts += 1
        if record.attempts >= settings.password_reset_max_attempts:
            record.used_at = now
            db.commit()
            raise HTTPException(
                status_code=429,
                detail="Too many incorrect attempts. Please request a new reset code.",
            )
        db.commit()
        raise HTTPException(status_code=400, detail=_INVALID_OTP_MESSAGE)

    return user, record


@router.post("/forgot-password", response_model=MessageResponse)
def forgot_password(data: ForgotPasswordRequest, db: DbDep):
    email = str(data.email).strip().lower()
    user = db.scalar(select(User).where(User.email == email))

    if user is None or not user.is_active:
        return MessageResponse(message=_FORGOT_PASSWORD_GENERIC_MESSAGE)

    cooldown_seconds = settings.password_reset_resend_cooldown_seconds
    if cooldown_seconds > 0:
        latest = db.scalar(
            select(PasswordResetOTP)
            .where(PasswordResetOTP.user_id == user.id)
            .order_by(PasswordResetOTP.created_at.desc())
        )
        if latest is not None:
            now = datetime.now(timezone.utc)
            if _as_utc(latest.created_at) + timedelta(seconds=cooldown_seconds) > now:
                return MessageResponse(message=_FORGOT_PASSWORD_GENERIC_MESSAGE)

    _create_and_send_password_reset_otp(db, user)
    return MessageResponse(message=_FORGOT_PASSWORD_GENERIC_MESSAGE)


@router.post("/verify-reset-otp", response_model=VerifyResetOTPResponse)
def verify_reset_otp(data: VerifyResetOTPRequest, db: DbDep):
    email = str(data.email).strip().lower()
    _validate_reset_otp(db, email, data.otp)
    return VerifyResetOTPResponse(
        valid=True,
        message="Code verified. You can now choose a new password.",
    )


@router.post("/reset-password", response_model=MessageResponse)
def reset_password(data: ResetPasswordRequest, db: DbDep):
    email = str(data.email).strip().lower()
    user, record = _validate_reset_otp(db, email, data.otp)

    now = datetime.now(timezone.utc)
    user.password_hash = hash_password(data.new_password)
    record.used_at = now

    # Invalidate any other unused reset OTPs for this user.
    other_otps = db.scalars(
        select(PasswordResetOTP).where(
            PasswordResetOTP.user_id == user.id,
            PasswordResetOTP.used_at.is_(None),
            PasswordResetOTP.id != record.id,
        )
    ).all()
    for other in other_otps:
        other.used_at = now

    # Revoke all active sessions so old refresh tokens cannot be used after password change.
    active_sessions = db.scalars(
        select(AuthSession).where(
            AuthSession.user_id == user.id,
            AuthSession.revoked_at.is_(None),
        )
    ).all()
    for session in active_sessions:
        session.revoked_at = now

    db.commit()
    return MessageResponse(
        message="Password updated successfully. You can now sign in with your new password."
    )


@router.post("/login", response_model=TokenResponse)
def login(data: LoginRequest, response: Response, db: DbDep):
    email = str(data.email).strip().lower()
    user = db.scalar(select(User).where(User.email == email))

    if (
        user is None
        or not user.is_active
        or not verify_password(data.password, user.password_hash)
    ):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    if not user.is_verified:
        raise HTTPException(
            status_code=403,
            detail="Please verify your email address before signing in.",
        )

    return issue_session(response, db, user)


@router.post("/refresh", response_model=TokenResponse)
def refresh(request: Request, response: Response, db: DbDep):
    cookie = request.cookies.get("refresh_token", "")
    try:
        session_id_text, raw_token = cookie.split(".", 1)
        session_id = uuid.UUID(session_id_text)
    except (ValueError, AttributeError):
        raise HTTPException(status_code=401, detail="Invalid refresh session")

    # Lock the row to serialize concurrent refresh attempts.
    session = db.scalar(
        select(AuthSession)
        .where(AuthSession.id == session_id)
        .with_for_update()
    )

    if session is None:
        raise HTTPException(status_code=401, detail="Invalid refresh session")

    now = datetime.now(timezone.utc)
    valid = secrets.compare_digest(
        session.refresh_token_hash,
        hash_refresh_token(raw_token),
    )

    expires_at = session.expires_at
    if expires_at.tzinfo is None:
        # SQLite does not preserve timezone metadata for DateTime columns.
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if session.revoked_at is not None or expires_at <= now:
        raise HTTPException(status_code=401, detail="Refresh session expired")

    if not valid:
        # Reuse of an old refresh token revokes this session.
        session.revoked_at = now
        db.commit()
        response.delete_cookie("refresh_token", path="/api/v1/auth")
        raise HTTPException(status_code=401, detail="Refresh session revoked")

    user = db.get(User, session.user_id)
    if user is None or not user.is_active:
        session.revoked_at = now
        db.commit()
        raise HTTPException(status_code=401, detail="Account unavailable")

    # Rotate the refresh token in the existing session.
    new_refresh = create_refresh_token()
    session.refresh_token_hash = hash_refresh_token(new_refresh)
    session.expires_at = refresh_expiry()
    db.commit()

    response.set_cookie(
        key="refresh_token",
        value=f"{session.id}.{new_refresh}",
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        path="/api/v1/auth",
        max_age=settings.refresh_token_days * 86400,
    )

    return TokenResponse(
        access_token=create_access_token(user.id, user.role),
        expires_in=settings.access_token_minutes * 60,
    )


@router.post("/logout", status_code=204)
def logout(
    request: Request,
    db: DbDep,
):
    logout_response = Response(status_code=204)
    cookie = request.cookies.get("refresh_token", "")
    try:
        session_id_text, raw_token = cookie.split(".", 1)
        session_id = uuid.UUID(session_id_text)
    except (ValueError, AttributeError):
        logout_response.delete_cookie("refresh_token", path="/api/v1/auth")
        return logout_response

    session = db.get(AuthSession, session_id)
    if (
        session is not None
        and secrets.compare_digest(
            session.refresh_token_hash,
            hash_refresh_token(raw_token),
        )
        and session.revoked_at is None
    ):
        session.revoked_at = datetime.now(timezone.utc)
        db.commit()

    logout_response.delete_cookie("refresh_token", path="/api/v1/auth")
    return logout_response


@router.get("/me", response_model=UserResponse)
def me(
    request: Request,
    db: DbDep,
):
    from app.api.dependencies import get_current_user

    user = get_current_user(
        credentials=_bearer_from_request(request),
        db=db,
    )
    return user_response(user)


def _bearer_from_request(request: Request):
    from fastapi.security import HTTPAuthorizationCredentials

    authorization = request.headers.get("Authorization", "")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        return None

    return HTTPAuthorizationCredentials(scheme=scheme, credentials=token)
=======

import secrets
import uuid
from datetime import datetime, timezone
from typing import Annotated

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import (
    create_access_token,
    create_refresh_token,
    hash_password,
    hash_refresh_token,
    refresh_expiry,
    verify_password,
)
from app.core.settings import get_settings
from app.models.auth_session import AuthSession
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])
settings = get_settings()
DbDep = Annotated[Session, Depends(get_db)]


def user_response(user: User) -> UserResponse:
    return UserResponse(
        id=str(user.id),
        email=user.email,
        role=user.role,
        is_active=user.is_active,
    )


def issue_session(
    response: Response,
    db: Session,
    user: User,
) -> TokenResponse:
    refresh = create_refresh_token()

    session = AuthSession(
        user_id=user.id,
        refresh_token_hash=hash_refresh_token(refresh),
        expires_at=refresh_expiry(),
    )
    db.add(session)
    db.commit()

    response.set_cookie(
        key="refresh_token",
        value=f"{session.id}.{refresh}",
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        path="/api/v1/auth",
        max_age=settings.refresh_token_days * 86400,
    )

    return TokenResponse(
        access_token=create_access_token(user.id, user.role),
        expires_in=settings.access_token_minutes * 60,
    )


@router.post("/register", response_model=UserResponse, status_code=201)
def register(data: RegisterRequest, db: DbDep):
    email = str(data.email).strip().lower()

    existing = db.scalar(select(User).where(User.email == email))
    if existing:
        raise HTTPException(status_code=409, detail="Unable to register this email")

    user = User(
        email=email,
        password_hash=hash_password(data.password),
        role="user",
    )
    db.add(user)

    try:
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Unable to register this email")
    except Exception:
        db.rollback()
        raise

    return user_response(user)


@router.post("/login", response_model=TokenResponse)
def login(data: LoginRequest, response: Response, db: DbDep):
    email = str(data.email).strip().lower()
    user = db.scalar(select(User).where(User.email == email))

    if (
        user is None
        or not user.is_active
        or not verify_password(data.password, user.password_hash)
    ):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    return issue_session(response, db, user)


@router.post("/refresh", response_model=TokenResponse)
def refresh(request: Request, response: Response, db: DbDep):
    cookie = request.cookies.get("refresh_token", "")
    try:
        session_id_text, raw_token = cookie.split(".", 1)
        session_id = uuid.UUID(session_id_text)
    except (ValueError, AttributeError):
        raise HTTPException(status_code=401, detail="Invalid refresh session")

    # Lock the row to serialize concurrent refresh attempts.
    session = db.scalar(
        select(AuthSession)
        .where(AuthSession.id == session_id)
        .with_for_update()
    )

    if session is None:
        raise HTTPException(status_code=401, detail="Invalid refresh session")

    now = datetime.now(timezone.utc)
    valid = secrets.compare_digest(
        session.refresh_token_hash,
        hash_refresh_token(raw_token),
    )

    expires_at = session.expires_at
    if expires_at.tzinfo is None:
        # SQLite does not preserve timezone metadata for DateTime columns.
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if session.revoked_at is not None or expires_at <= now:
        raise HTTPException(status_code=401, detail="Refresh session expired")

    if not valid:
        # Reuse of an old refresh token revokes this session.
        session.revoked_at = now
        db.commit()
        response.delete_cookie("refresh_token", path="/api/v1/auth")
        raise HTTPException(status_code=401, detail="Refresh session revoked")

    user = db.get(User, session.user_id)
    if user is None or not user.is_active:
        session.revoked_at = now
        db.commit()
        raise HTTPException(status_code=401, detail="Account unavailable")

    # Rotate the refresh token in the existing session.
    new_refresh = create_refresh_token()
    session.refresh_token_hash = hash_refresh_token(new_refresh)
    session.expires_at = refresh_expiry()
    db.commit()

    response.set_cookie(
        key="refresh_token",
        value=f"{session.id}.{new_refresh}",
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        path="/api/v1/auth",
        max_age=settings.refresh_token_days * 86400,
    )

    return TokenResponse(
        access_token=create_access_token(user.id, user.role),
        expires_in=settings.access_token_minutes * 60,
    )


@router.post("/logout", status_code=204)
def logout(
    request: Request,
    db: DbDep,
):
    logout_response = Response(status_code=204)
    cookie = request.cookies.get("refresh_token", "")
    try:
        session_id_text, raw_token = cookie.split(".", 1)
        session_id = uuid.UUID(session_id_text)
    except (ValueError, AttributeError):
        logout_response.delete_cookie("refresh_token", path="/api/v1/auth")
        return logout_response

    session = db.get(AuthSession, session_id)
    if (
        session is not None
        and secrets.compare_digest(
            session.refresh_token_hash,
            hash_refresh_token(raw_token),
        )
        and session.revoked_at is None
    ):
        session.revoked_at = datetime.now(timezone.utc)
        db.commit()

    logout_response.delete_cookie("refresh_token", path="/api/v1/auth")
    return logout_response


@router.get("/me", response_model=UserResponse)
def me(
    request: Request,
    db: DbDep,
):
    from app.api.dependencies import get_current_user

    user = get_current_user(
        credentials=_bearer_from_request(request),
        db=db,
    )
    return user_response(user)


def _bearer_from_request(request: Request):
    from fastapi.security import HTTPAuthorizationCredentials

    authorization = request.headers.get("Authorization", "")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        return None

    return HTTPAuthorizationCredentials(scheme=scheme, credentials=token)
>>>>>>> b4abb6a86acae37450323819053de10423ea1772
