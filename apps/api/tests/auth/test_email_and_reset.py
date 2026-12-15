from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.core.email import memory_sender
from app.modules.auth.models import UserToken
from tests.auth.helpers import AUTH, PASSWORD, error_code, last_email_token, login, me, register

NEW_PASSWORD = "a brand new passphrase"


def expire_all_user_tokens(db: Session) -> None:
    db.execute(update(UserToken).values(expires_at=datetime.now(UTC) - timedelta(seconds=1)))
    db.commit()


# --- Email verification ------------------------------------------------------------------


def test_verify_email(client: TestClient, make_client: Callable[[], TestClient]) -> None:
    register(client)
    token = last_email_token("/verify-email")
    # The link may be opened on another device, without a session.
    response = make_client().post(f"{AUTH}/verify-email", json={"token": token})
    assert response.status_code == 200
    assert response.json()["email_verified"] is True
    assert me(client).json()["email_verified"] is True


def test_verification_token_is_single_use(client: TestClient) -> None:
    register(client)
    token = last_email_token("/verify-email")
    assert client.post(f"{AUTH}/verify-email", json={"token": token}).status_code == 200
    response = client.post(f"{AUTH}/verify-email", json={"token": token})
    assert response.status_code == 400
    assert error_code(response) == "invalid_token"


def test_expired_or_unknown_verification_token(client: TestClient, db: Session) -> None:
    register(client)
    token = last_email_token("/verify-email")
    expire_all_user_tokens(db)
    for bad in (token, "x" * 43):
        response = client.post(f"{AUTH}/verify-email", json={"token": bad})
        assert response.status_code == 400
        assert error_code(response) == "invalid_token"


def test_resend_replaces_previous_link(client: TestClient) -> None:
    register(client)
    first = last_email_token("/verify-email")
    assert client.post(f"{AUTH}/verify-email/resend").status_code == 202
    second = last_email_token("/verify-email")
    assert first != second
    assert client.post(f"{AUTH}/verify-email", json={"token": first}).status_code == 400
    assert client.post(f"{AUTH}/verify-email", json={"token": second}).status_code == 200


def test_resend_does_nothing_once_verified(client: TestClient) -> None:
    register(client)
    client.post(f"{AUTH}/verify-email", json={"token": last_email_token("/verify-email")})
    sent = len(memory_sender.outbox)
    assert client.post(f"{AUTH}/verify-email/resend").status_code == 202
    assert len(memory_sender.outbox) == sent


def test_resend_requires_authentication(client: TestClient) -> None:
    assert client.post(f"{AUTH}/verify-email/resend").status_code == 401


# --- Password reset ----------------------------------------------------------------------


def request_reset(client: TestClient, email: str = "claire@example.com") -> None:
    response = client.post(f"{AUTH}/password-reset/request", json={"email": email})
    assert response.status_code == 202


def test_reset_request_does_not_reveal_accounts(client: TestClient) -> None:
    register(client)
    memory_sender.outbox.clear()
    known = client.post(f"{AUTH}/password-reset/request", json={"email": "claire@example.com"})
    unknown = client.post(f"{AUTH}/password-reset/request", json={"email": "ghost@example.com"})
    assert known.status_code == unknown.status_code == 202
    assert known.content == unknown.content
    assert [m.to for m in memory_sender.outbox] == ["claire@example.com"]


def test_reset_password_flow(client: TestClient, make_client: Callable[[], TestClient]) -> None:
    register(client)
    other_device = make_client()
    login(other_device)
    request_reset(client)
    token = last_email_token("/reset-password")

    response = make_client().post(
        f"{AUTH}/password-reset/confirm", json={"token": token, "new_password": NEW_PASSWORD}
    )
    assert response.status_code == 204

    # Every existing session is signed out.
    assert me(client).status_code == 401
    assert me(other_device).status_code == 401
    # Old password no longer works; new one does.
    assert login(make_client(), password=PASSWORD).status_code == 401
    fresh = make_client()
    assert login(fresh, password=NEW_PASSWORD).status_code == 200
    # Using the emailed link also proves the address.
    assert me(fresh).json()["email_verified"] is True


def test_reset_token_is_single_use_and_expires(client: TestClient, db: Session) -> None:
    register(client)
    request_reset(client)
    token = last_email_token("/reset-password")
    body = {"token": token, "new_password": NEW_PASSWORD}
    assert client.post(f"{AUTH}/password-reset/confirm", json=body).status_code == 204
    reused = client.post(f"{AUTH}/password-reset/confirm", json=body)
    assert reused.status_code == 400
    assert error_code(reused) == "invalid_token"

    request_reset(client)
    expire_all_user_tokens(db)
    expired = client.post(
        f"{AUTH}/password-reset/confirm",
        json={"token": last_email_token("/reset-password"), "new_password": NEW_PASSWORD},
    )
    assert expired.status_code == 400


def test_new_reset_request_invalidates_older_link(client: TestClient) -> None:
    register(client)
    request_reset(client)
    first = last_email_token("/reset-password")
    request_reset(client)
    response = client.post(
        f"{AUTH}/password-reset/confirm", json={"token": first, "new_password": NEW_PASSWORD}
    )
    assert response.status_code == 400


def test_reset_rejects_weak_password(client: TestClient) -> None:
    register(client)
    request_reset(client)
    response = client.post(
        f"{AUTH}/password-reset/confirm",
        json={"token": last_email_token("/reset-password"), "new_password": "short"},
    )
    assert response.status_code == 422
