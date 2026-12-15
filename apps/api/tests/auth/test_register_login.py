from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.email import memory_sender
from app.modules.auth.cookies import ACCESS_COOKIE, REFRESH_COOKIE, SESSION_HINT_COOKIE
from app.modules.auth.passwords import needs_rehash
from app.modules.users.models import User
from tests.auth.helpers import AUTH, PASSWORD, error_code, login, me, register


def test_register_creates_account_and_signs_in(client: TestClient, db: Session) -> None:
    response = register(client, email="  Claire@Example.COM ")
    body = response.json()
    assert body["email"] == "claire@example.com"
    assert body["timezone"] == "Asia/Kolkata"
    assert body["email_verified"] is False
    assert "password" not in response.text

    cookies = response.headers.get_list("set-cookie")
    access = next(c for c in cookies if c.startswith(f"{ACCESS_COOKIE}="))
    refresh = next(c for c in cookies if c.startswith(f"{REFRESH_COOKIE}="))
    hint = next(c for c in cookies if c.startswith(f"{SESSION_HINT_COOKIE}="))
    assert hint.startswith(f"{SESSION_HINT_COOKIE}=1;")
    for cookie in (access, refresh, hint):
        assert "HttpOnly" in cookie
        assert "SameSite=lax" in cookie
    assert "Path=/api/v1/auth" in refresh

    assert me(client).json()["id"] == body["id"]

    user = db.scalars(select(User)).one()
    assert user.password_hash.startswith("$argon2id$")
    assert PASSWORD not in user.password_hash


def test_register_sends_verification_email(client: TestClient) -> None:
    register(client)
    [message] = memory_sender.outbox
    assert message.to == "claire@example.com"
    assert "/verify-email?token=" in message.text


def test_duplicate_email_rejected_case_insensitively(client: TestClient) -> None:
    register(client, email="claire@example.com")
    response = client.post(
        f"{AUTH}/register",
        json={"name": "C", "email": "CLAIRE@example.com", "password": PASSWORD},
    )
    assert response.status_code == 409
    assert error_code(response) == "email_taken"


def test_register_validation(client: TestClient) -> None:
    base = {"name": "Claire", "email": "c@example.com", "password": PASSWORD}
    cases = [
        base | {"password": "short"},
        base | {"email": "not-an-email"},
        base | {"timezone": "Mars/Olympus"},
        base | {"name": "   "},
        base | {"is_admin": True},
    ]
    for body in cases:
        response = client.post(f"{AUTH}/register", json=body)
        assert response.status_code == 422, body
        assert error_code(response) == "validation_error"


def test_default_timezone_is_utc(client: TestClient) -> None:
    response = client.post(
        f"{AUTH}/register", json={"name": "C", "email": "c@example.com", "password": PASSWORD}
    )
    assert response.json()["timezone"] == "UTC"


def test_passwords_are_not_trimmed(client: TestClient, make_client) -> None:  # type: ignore[no-untyped-def]
    register(client, password="  spaced out  ")
    assert login(make_client(), password="spaced out").status_code == 401
    assert login(make_client(), password="  spaced out  ").status_code == 200


def test_login_success(client: TestClient, make_client) -> None:  # type: ignore[no-untyped-def]
    register(client)
    other = make_client()
    response = login(other, email="CLAIRE@example.com")
    assert response.status_code == 200
    assert response.json()["email"] == "claire@example.com"
    assert me(other).status_code == 200


def test_login_failures_are_indistinguishable(client: TestClient) -> None:
    register(client)
    wrong_password = login(client, password="wrong password!")
    unknown_email = login(client, email="nobody@example.com")
    for response in (wrong_password, unknown_email):
        assert response.status_code == 401
        assert error_code(response) == "invalid_credentials"
    assert wrong_password.json()["error"]["message"] == unknown_email.json()["error"]["message"]


def test_login_upgrades_outdated_hash(client: TestClient, db: Session) -> None:
    from argon2 import PasswordHasher

    register(client)
    user = db.scalars(select(User)).one()
    user.password_hash = PasswordHasher(time_cost=1, memory_cost=8192).hash(PASSWORD)
    db.commit()
    assert needs_rehash(user.password_hash)

    assert login(client).status_code == 200
    db.refresh(user)
    assert not needs_rehash(user.password_hash)
