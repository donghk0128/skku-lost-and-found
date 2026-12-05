"""Core authentication-flow tests that do not send a real email."""
import os
from datetime import timedelta

import pytest
from sqlalchemy.orm import Session

# These must exist before application modules read their settings.
os.environ["DATABASE_URL"] = "sqlite+pysqlite:///:memory:"
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-that-is-long-enough")

from app.auth.schemas import LoginRequest, SignUpRequest
from app.auth.repository import AuthRepository
from app.auth.service import AuthService
from app.core import security
from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.core.errors import ApiError
from app.core.security import hash_secret, utc_now
from app.users.model import User
from app.users.repository import UserRepository


class FakeEmailClient:
    """Captures the code so the authentication rules can be tested locally."""

    sent_to: str | None = None
    last_code: str | None = None

    def send_verification_code(self, recipient_email: str, code: str) -> None:
        self.sent_to = recipient_email
        self.last_code = code


@pytest.fixture()
def db() -> Session:

    if engine.dialect.name != "sqlite":
        raise RuntimeError("Auth tests must use SQLite; refusing to modify another database.")

    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def two_school_domains(monkeypatch) -> None:
    settings = get_settings().model_copy(update={"allowed_email_domain": "skku.edu, G.SKku.EDU "})
    monkeypatch.setattr("app.auth.service.get_settings", lambda: settings)


@pytest.mark.parametrize("email, expected", [
    ("student@skku.edu", "student@skku.edu"),
    ("Student@G.SKku.EDU", "student@g.skku.edu"),
])
def test_configured_domains_can_receive_code(db: Session, two_school_domains, email: str, expected: str) -> None:
    sender = FakeEmailClient()
    AuthService(sender).send_verification_code(db, email)
    assert sender.sent_to == expected


@pytest.mark.parametrize("email", [
    "student@not-skku.edu", "student@skku.edu.example",
    "student@other.g.skku.edu", "student@g.skku.edu.example",
    "student@skku.edu@g.skku.edu",
])
def test_other_domains_cannot_receive_code(db: Session, two_school_domains, email: str) -> None:
    service = AuthService(FakeEmailClient())

    with pytest.raises(ApiError) as error:
        service.send_verification_code(db, email)

    assert error.value.code == "invalid_university_email"
    assert "@skku.edu" in error.value.message
    assert "@g.skku.edu" in error.value.message


def test_failed_delivery_does_not_persist_code_or_block_retry(db: Session) -> None:
    class FailedEmailClient:
        def send_verification_code(self, recipient_email: str, code: str) -> None:
            raise ApiError(503, "email_delivery_failed", "Delivery failed")

    email = "retry@skku.edu"
    with pytest.raises(ApiError) as error:
        AuthService(FailedEmailClient()).send_verification_code(db, email)
    assert error.value.code == "email_delivery_failed"
    assert AuthRepository.get_latest_unverified_verification(db, email) is None

    sender = FakeEmailClient()
    service = AuthService(sender)
    service.send_verification_code(db, email)
    assert sender.last_code is not None
    with pytest.raises(ApiError) as error:
        service.send_verification_code(db, email)
    assert error.value.code == "verification_resend_cooldown"


@pytest.mark.parametrize("email", ["Student@SKku.EDU", "Student@G.SKku.EDU"])
def test_signup_login_refresh_and_logout_flow(db: Session, two_school_domains, email: str) -> None:
    email_client = FakeEmailClient()
    service = AuthService(email_client)

    service.send_verification_code(db, email)
    assert email_client.sent_to == email.lower()
    assert email_client.last_code is not None

    with pytest.raises(ApiError) as error:
        service.verify_email_code(db, email, "000000")
    assert error.value.code == "invalid_verification_code"

    service.verify_email_code(db, email, email_client.last_code)
    user, access_token, refresh_token = service.signup(
        db,
        SignUpRequest(email=email, nickname="테스터", password="safe-password-123"),
    )
    assert user.email == email.lower()
    assert access_token
    assert refresh_token
    assert UserRepository.get_by_email(db, user.email) is not None

    _, login_access_token, login_refresh_token = service.login(
        db,
        LoginRequest(email=email, password="safe-password-123"),
    )
    assert login_access_token
    assert service.refresh(db, login_refresh_token)

    service.logout(db, login_refresh_token)
    with pytest.raises(ApiError) as error:
        service.refresh(db, login_refresh_token)
    assert error.value.code == "invalid_refresh_token"


def test_login_refresh_token_remains_valid_across_second_boundary(
    db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = User(
        email="boundary@skku.edu",
        nickname="테스터",
        password_hash=hash_secret("safe-password-123"),
        email_verified_at=utc_now(),
    )
    db.add(user)
    db.commit()

    start = utc_now()
    calls = 0

    def token_clock():
        nonlocal calls
        calls += 1
        return start if calls <= 2 else start + timedelta(seconds=1)

    monkeypatch.setattr(security, "utc_now", token_clock)
    service = AuthService(FakeEmailClient())
    _, _, refresh_token = service.login(
        db, LoginRequest(email=user.email, password="safe-password-123")
    )

    assert service.refresh(db, refresh_token)


def test_expired_code_and_attempt_limit_are_enforced(db: Session) -> None:
    email_client = FakeEmailClient()
    service = AuthService(email_client)

    expired_email = "expired@skku.edu"
    service.send_verification_code(db, expired_email)
    expired = AuthRepository.get_latest_unverified_verification(db, expired_email)
    assert expired is not None
    expired.expires_at = utc_now() - timedelta(seconds=1)
    db.commit()
    with pytest.raises(ApiError) as error:
        service.verify_email_code(db, expired_email, email_client.last_code or "000000")
    assert error.value.code == "verification_expired"

    limited_email = "limited@skku.edu"
    service.send_verification_code(db, limited_email)
    for _ in range(5):
        with pytest.raises(ApiError) as error:
            service.verify_email_code(db, limited_email, "000000")
        assert error.value.code == "invalid_verification_code"
    with pytest.raises(ApiError) as error:
        service.verify_email_code(db, limited_email, "000000")
    assert error.value.code == "verification_attempts_exceeded"


def test_unverified_or_consumed_verification_cannot_create_another_account(db: Session) -> None:
    email_client = FakeEmailClient()
    service = AuthService(email_client)

    with pytest.raises(ApiError) as error:
        service.signup(
            db,
            SignUpRequest(email="unverified@skku.edu", nickname="미인증", password="safe-password-123"),
        )
    assert error.value.code == "email_not_verified"

    email = "consumed@skku.edu"
    service.send_verification_code(db, email)
    service.verify_email_code(db, email, email_client.last_code or "000000")
    user, _, _ = service.signup(
        db,
        SignUpRequest(email=email, nickname="소비됨", password="safe-password-123"),
    )
    assert AuthRepository.get_verified_verification(db, email, utc_now()) is None

    # Removing only the user simulates a future administrative cleanup; the consumed
    # verification itself must still never authorize another signup.
    db.delete(user)
    db.commit()
    with pytest.raises(ApiError) as error:
        service.signup(
            db,
            SignUpRequest(email=email, nickname="재사용", password="safe-password-123"),
        )
    assert error.value.code == "email_not_verified"
