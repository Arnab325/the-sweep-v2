"""Unit and integration tests for forgot-password OTP flow."""

import os
from datetime import datetime, timedelta, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("JWT_SECRET", "test-secret-key-that-is-at-least-32-chars-long")

from app.api import auth as auth_api
from app.core.database import Base, get_db
from app.core.security import hash_password
from app.core.settings import get_settings
from app.models.auth_session import AuthSession
from app.models.password_reset import PasswordResetOTP
from app.models.user import User
from app.services import email_service


@pytest.fixture()
def client_and_db(tmp_path, monkeypatch):
    db_file = tmp_path / "reset_test.sqlite"
    test_engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    TestSession = sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(bind=test_engine)

    sent_otps: list[tuple[str, str]] = []

    def fake_send(recipient_email: str, otp: str) -> None:
        sent_otps.append((recipient_email, otp))

    monkeypatch.setattr(auth_api, "send_password_reset_otp_email", fake_send)

    app = FastAPI()
    app.include_router(auth_api.router)

    def override_get_db():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as client:
        yield client, TestSession, sent_otps

    test_engine.dispose()


def _create_verified_user(SessionLocal, email: str, password: str) -> User:
    with SessionLocal() as db:
        user = User(
            email=email,
            password_hash=hash_password(password),
            role="user",
            is_verified=True,
            verified_at=datetime.now(timezone.utc),
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user


def test_forgot_verify_and_reset_password_revokes_sessions(client_and_db):
    client, SessionLocal, sent_otps = client_and_db
    _create_verified_user(SessionLocal, "alice@example.com", "old-strong-password-1")

    # Log in to create an active refresh session
    login_old = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "old-strong-password-1"},
    )
    assert login_old.status_code == 200

    # Unknown email returns generic 200 without sending OTP
    unknown = client.post("/api/v1/auth/forgot-password", json={"email": "missing@example.com"})
    assert unknown.status_code == 200
    assert sent_otps == []

    # Request OTP for real user
    req = client.post("/api/v1/auth/forgot-password", json={"email": "Alice@Example.com"})
    assert req.status_code == 200
    assert len(sent_otps) == 1
    assert sent_otps[0][0] == "alice@example.com"
    otp = sent_otps[0][1]
    assert len(otp) == 6 and otp.isdigit()

    # Cooldown blocks immediate duplicate OTP send
    req_again = client.post("/api/v1/auth/forgot-password", json={"email": "alice@example.com"})
    assert req_again.status_code == 200
    assert len(sent_otps) == 1

    # Wrong OTP fails
    wrong = client.post(
        "/api/v1/auth/verify-reset-otp",
        json={"email": "alice@example.com", "otp": "000000" if otp != "000000" else "999999"},
    )
    assert wrong.status_code == 400

    # Correct OTP succeeds
    valid = client.post(
        "/api/v1/auth/verify-reset-otp",
        json={"email": "alice@example.com", "otp": otp},
    )
    assert valid.status_code == 200
    assert valid.json()["valid"] is True

    # Reset password with OTP
    reset = client.post(
        "/api/v1/auth/reset-password",
        json={
            "email": "alice@example.com",
            "otp": otp,
            "new_password": "brand-new-password-2",
        },
    )
    assert reset.status_code == 200

    # Reusing the same OTP fails
    reuse = client.post(
        "/api/v1/auth/reset-password",
        json={
            "email": "alice@example.com",
            "otp": otp,
            "new_password": "another-new-password-3",
        },
    )
    assert reuse.status_code == 400

    # Old password no longer works; new password works
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "alice@example.com", "password": "old-strong-password-1"},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "alice@example.com", "password": "brand-new-password-2"},
        ).status_code
        == 200
    )

    # Prior session was revoked
    with SessionLocal() as db:
        sessions = db.query(AuthSession).all()
        assert sessions[0].revoked_at is not None


def test_otp_lockout_after_max_attempts_and_expiry(client_and_db):
    client, SessionLocal, sent_otps = client_and_db
    _create_verified_user(SessionLocal, "bob@example.com", "strong-password-123")

    client.post("/api/v1/auth/forgot-password", json={"email": "bob@example.com"})
    otp = sent_otps[0][1]
    wrong_otp = "000000" if otp != "000000" else "999999"

    settings = get_settings()
    for i in range(settings.password_reset_max_attempts):
        resp = client.post(
            "/api/v1/auth/verify-reset-otp",
            json={"email": "bob@example.com", "otp": wrong_otp},
        )
        if i < settings.password_reset_max_attempts - 1:
            assert resp.status_code == 400
        else:
            assert resp.status_code == 429

    # Even the correct OTP is now invalidated
    after_lockout = client.post(
        "/api/v1/auth/verify-reset-otp",
        json={"email": "bob@example.com", "otp": otp},
    )
    assert after_lockout.status_code == 400

    # Expire past cooldown and verify expiry handling
    with SessionLocal() as db:
        row = db.query(PasswordResetOTP).one()
        row.created_at = datetime.now(timezone.utc) - timedelta(hours=1)
        db.commit()

    client.post("/api/v1/auth/forgot-password", json={"email": "bob@example.com"})
    otp2 = sent_otps[1][1]
    with SessionLocal() as db:
        latest = (
            db.query(PasswordResetOTP)
            .filter(PasswordResetOTP.used_at.is_(None))
            .one()
        )
        latest.expires_at = datetime.now(timezone.utc) - timedelta(seconds=10)
        db.commit()

    expired = client.post(
        "/api/v1/auth/verify-reset-otp",
        json={"email": "bob@example.com", "otp": otp2},
    )
    assert expired.status_code == 400
    assert "expired" in expired.json()["detail"].lower()


def test_send_password_reset_otp_email_uses_resend(monkeypatch):
    captured: dict = {}
    settings = get_settings()
    monkeypatch.setattr(settings, "resend_api_key", "re_test_123456")
    monkeypatch.setattr(settings, "resend_from_email", "The Sweep <onboarding@resend.dev>")
    monkeypatch.setattr(settings, "frontend_origin", "http://localhost:3000")

    class DummyResponse:
        status_code = 200

        def raise_for_status(self):
            return None

    class DummyClient:
        def __init__(self, timeout):
            captured["timeout"] = timeout

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, headers, json):
            captured["url"] = url
            captured["headers"] = headers
            captured["json"] = json
            return DummyResponse()

    monkeypatch.setattr(email_service.httpx, "Client", DummyClient)
    email_service.send_password_reset_otp_email("bob@example.com", "482910")

    assert captured["url"] == "https://api.resend.com/emails"
    assert captured["headers"]["Authorization"] == "Bearer re_test_123456"
    assert captured["json"]["to"] == ["bob@example.com"]
    assert "482910" in captured["json"]["html"]
    assert "482910" in captured["json"]["text"]
