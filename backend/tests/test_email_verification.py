"""Unit and integration tests for Resend email verification."""

import os
from datetime import datetime, timedelta, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("JWT_SECRET", "test-secret-key-that-is-at-least-32-chars-long")

from app.core import database
from app.core.database import Base, ensure_email_verification_schema, get_db
from app.core.settings import get_settings
from app.models.email_verification import EmailVerificationToken
from app.models.user import User
from app.api import auth as auth_api
from app.services import email_service


@pytest.fixture()
def client_and_db(tmp_path, monkeypatch):
    db_file = tmp_path / "verify_test.sqlite"
    test_engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    TestSession = sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(bind=test_engine)

    sent_emails: list[tuple[str, str]] = []

    def fake_send(recipient_email: str, raw_token: str) -> None:
        sent_emails.append((recipient_email, raw_token))

    monkeypatch.setattr(auth_api, "send_verification_email", fake_send)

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
        yield client, TestSession, sent_emails

    test_engine.dispose()


def test_register_requires_verification_before_login(client_and_db):
    client, SessionLocal, sent_emails = client_and_db

    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "NewUser@Example.com", "password": "strong-password-123"},
    )
    assert reg.status_code == 201
    body = reg.json()
    assert body["email"] == "newuser@example.com"
    assert body["is_verified"] is False
    assert body["verification_email_sent"] is True
    assert len(sent_emails) == 1
    assert sent_emails[0][0] == "newuser@example.com"
    raw_token = sent_emails[0][1]

    # Login blocked before verification
    login_before = client.post(
        "/api/v1/auth/login",
        json={"email": "newuser@example.com", "password": "strong-password-123"},
    )
    assert login_before.status_code == 403
    assert "verify your email" in login_before.json()["detail"].lower()

    # Invalid token rejected
    bad_verify = client.post(
        "/api/v1/auth/verify-email",
        json={"token": "invalid-token-value-123456"},
    )
    assert bad_verify.status_code == 400

    # Valid token verifies user
    good_verify = client.post(
        "/api/v1/auth/verify-email",
        json={"token": raw_token},
    )
    assert good_verify.status_code == 200
    assert good_verify.json()["verified"] is True

    # Reusing the same token fails
    reuse_verify = client.post(
        "/api/v1/auth/verify-email",
        json={"token": raw_token},
    )
    assert reuse_verify.status_code == 400

    # Login succeeds after verification
    login_after = client.post(
        "/api/v1/auth/login",
        json={"email": "newuser@example.com", "password": "strong-password-123"},
    )
    assert login_after.status_code == 200
    assert login_after.json()["access_token"]

    with SessionLocal() as db:
        user = db.query(User).filter_by(email="newuser@example.com").one()
        assert user.is_verified is True
        assert user.verified_at is not None


def test_expired_token_and_resend_flow(client_and_db, monkeypatch):
    client, SessionLocal, sent_emails = client_and_db

    client.post(
        "/api/v1/auth/register",
        json={"email": "expire@example.com", "password": "strong-password-123"},
    )
    first_token = sent_emails[0][1]

    # Expire the token and move created_at past cooldown
    past = datetime.now(timezone.utc) - timedelta(hours=2)
    with SessionLocal() as db:
        row = db.query(EmailVerificationToken).one()
        row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
        row.created_at = past
        db.commit()

    expired = client.post("/api/v1/auth/verify-email", json={"token": first_token})
    assert expired.status_code == 400
    assert "expired" in expired.json()["detail"].lower()

    # Unknown email returns generic 200 without sending
    unknown = client.post(
        "/api/v1/auth/resend-verification",
        json={"email": "nobody@example.com"},
    )
    assert unknown.status_code == 200
    assert len(sent_emails) == 1

    # Eligible resend issues a fresh token
    resend = client.post(
        "/api/v1/auth/resend-verification",
        json={"email": "expire@example.com"},
    )
    assert resend.status_code == 200
    assert len(sent_emails) == 2

    # Immediate second resend is suppressed by cooldown
    resend_soon = client.post(
        "/api/v1/auth/resend-verification",
        json={"email": "expire@example.com"},
    )
    assert resend_soon.status_code == 200
    assert len(sent_emails) == 2

    # New token works
    ok = client.post("/api/v1/auth/verify-email", json={"token": sent_emails[1][1]})
    assert ok.status_code == 200


def test_register_succeeds_even_if_resend_key_missing(client_and_db, monkeypatch):
    client, _SessionLocal, _sent_emails = client_and_db

    def fail_send(_recipient: str, _token: str) -> None:
        raise RuntimeError("RESEND_API_KEY is not configured.")

    monkeypatch.setattr(auth_api, "send_verification_email", fail_send)

    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "nokey@example.com", "password": "strong-password-123"},
    )
    assert reg.status_code == 201
    assert reg.json()["verification_email_sent"] is False
    assert reg.json()["is_verified"] is False


def test_send_verification_email_calls_resend_api(monkeypatch):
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
    email_service.send_verification_email("alice@example.com", "tok_abc123")

    assert captured["url"] == "https://api.resend.com/emails"
    assert captured["headers"]["Authorization"] == "Bearer re_test_123456"
    assert captured["json"]["to"] == ["alice@example.com"]
    assert "http://localhost:3000/verify-email?token=tok_abc123" in captured["json"]["html"]


def test_ensure_email_verification_schema_migrates_legacy_users(tmp_path, monkeypatch):
    legacy_db = tmp_path / "legacy.sqlite"
    legacy_engine = create_engine(f"sqlite:///{legacy_db}")
    with legacy_engine.begin() as conn:
        conn.execute(
            text(
                "CREATE TABLE users ("
                "id VARCHAR(36) PRIMARY KEY, "
                "email VARCHAR(320) NOT NULL, "
                "password_hash VARCHAR(512) NOT NULL, "
                "role VARCHAR(20) NOT NULL, "
                "is_active BOOLEAN NOT NULL, "
                "created_at DATETIME NOT NULL)"
            )
        )
        conn.execute(
            text(
                "INSERT INTO users VALUES ("
                "'11111111-1111-1111-1111-111111111111', "
                "'old@example.com', 'hash', 'user', 1, '2026-01-01 00:00:00')"
            )
        )

    monkeypatch.setattr(database, "engine", legacy_engine)
    ensure_email_verification_schema()
    # Second call should be a safe no-op
    ensure_email_verification_schema()

    cols = {c["name"] for c in inspect(legacy_engine).get_columns("users")}
    assert "is_verified" in cols
    assert "verified_at" in cols

    with legacy_engine.connect() as conn:
        is_verified = conn.execute(
            text("SELECT is_verified FROM users WHERE email = 'old@example.com'")
        ).scalar_one()
    assert bool(is_verified) is True
    legacy_engine.dispose()
