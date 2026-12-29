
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
