import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import jwt
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.modules.auth.cookies import (
    ACCESS_COOKIE,
    REFRESH_COOKIE,
    REFRESH_COOKIE_PATH,
    SESSION_HINT_COOKIE,
)
from app.modules.auth.models import RefreshToken
from app.modules.auth.tokens import ALGORITHM, create_access_token
from app.modules.users.models import User
from tests.auth.helpers import AUTH, error_code, login, me, register

ClientFactory = Callable[[], TestClient]


def cookie(client: TestClient, name: str) -> str:
    value = client.cookies.get(name)
    assert value, f"missing cookie {name}"
    return value


def with_cookies(
    factory: ClientFactory, access: str | None = None, refresh: str | None = None
) -> TestClient:
    """A fresh 'browser' holding exactly the given (possibly stolen/stale) cookies."""
    browser = factory()
    if access:
        browser.cookies.set(ACCESS_COOKIE, access, domain="testserver.local", path="/")
    if refresh:
        browser.cookies.set(
            REFRESH_COOKIE, refresh, domain="testserver.local", path=REFRESH_COOKIE_PATH
        )
    return browser


# --- Access tokens -----------------------------------------------------------------------


def test_protected_route_requires_authentication(client: TestClient) -> None:
    response = me(client)
    assert response.status_code == 401
    assert error_code(response) == "unauthorized"


def test_rejects_tampered_expired_and_foreign_tokens(
    client: TestClient, make_client: ClientFactory, db: Session
) -> None:
    register(client)
    user = db.scalars(select(User)).one()
    session_id = db.scalars(select(RefreshToken.family_id)).one()
    valid = cookie(client, ACCESS_COOKIE)

    expired = create_access_token(user.id, session_id, datetime.now(UTC) - timedelta(hours=1))
    foreign = jwt.encode(
        {
            "sub": str(user.id),
            "sid": str(session_id),
            "type": "access",
            "iat": datetime.now(UTC),
            "exp": datetime.now(UTC) + timedelta(minutes=5),
        },
        "attacker-secret-attacker-secret-attacker",
        algorithm=ALGORITHM,
    )
    unsigned = jwt.encode(
        {
            "sub": str(user.id),
            "sid": str(session_id),
            "type": "access",
            "iat": datetime.now(UTC),
            "exp": datetime.now(UTC) + timedelta(minutes=5),
        },
        None,
        algorithm="none",
    )
    tampered = valid[:-4] + ("AAAA" if not valid.endswith("AAAA") else "BBBB")
    refresh_as_access = cookie(client, REFRESH_COOKIE)

    for token in (expired, foreign, unsigned, tampered, refresh_as_access):
        response = me(with_cookies(make_client, access=token))
        assert response.status_code == 401
        assert error_code(response) == "token_invalid"


def test_token_for_unknown_session_rejected(
    client: TestClient, make_client: ClientFactory, db: Session
) -> None:
    register(client)
    user = db.scalars(select(User)).one()
    forged_session = create_access_token(user.id, uuid.uuid4(), datetime.now(UTC))
    response = me(with_cookies(make_client, access=forged_session))
    assert response.status_code == 401
    assert error_code(response) == "session_revoked"


# --- Refresh rotation --------------------------------------------------------------------


def test_refresh_rotates_tokens(client: TestClient, db: Session) -> None:
    register(client)
    old_access, old_refresh = cookie(client, ACCESS_COOKIE), cookie(client, REFRESH_COOKIE)

    response = client.post(f"{AUTH}/refresh")
    assert response.status_code == 204
    assert cookie(client, REFRESH_COOKIE) != old_refresh
    assert cookie(client, ACCESS_COOKIE) != old_access
    assert me(client).status_code == 200

    rows = db.scalars(select(RefreshToken)).all()
    assert len(rows) == 2
    rotated = next(r for r in rows if r.replaced_by_id is not None)
    current = next(r for r in rows if r.replaced_by_id is None)
    assert rotated.revoked_at is not None
    assert rotated.replaced_by_id == current.id
    assert current.revoked_at is None
    assert rotated.family_id == current.family_id


def test_reusing_rotated_token_revokes_session(
    client: TestClient, make_client: ClientFactory, db: Session
) -> None:
    register(client)
    stolen = cookie(client, REFRESH_COOKIE)
    assert client.post(f"{AUTH}/refresh").status_code == 204
    # Pretend the rotation happened long enough ago that it can't be a benign race.
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.revoked_at.is_not(None))
        .values(revoked_at=datetime.now(UTC) - timedelta(minutes=5))
    )
    db.commit()

    attacker = with_cookies(make_client, refresh=stolen)
    response = attacker.post(f"{AUTH}/refresh")
    assert response.status_code == 401
    assert error_code(response) == "session_revoked"

    # The legitimate user's current session is ended too.
    assert me(client).status_code == 401
    assert client.post(f"{AUTH}/refresh").status_code == 401
    assert db.scalar(select(RefreshToken).where(RefreshToken.revoked_at.is_(None))) is None


def test_concurrent_refresh_within_grace_window_is_allowed(
    client: TestClient, make_client: ClientFactory
) -> None:
    register(client)
    first_refresh = cookie(client, REFRESH_COOKIE)
    assert client.post(f"{AUTH}/refresh").status_code == 204

    second_tab = with_cookies(make_client, refresh=first_refresh)
    assert second_tab.post(f"{AUTH}/refresh").status_code == 204
    assert me(second_tab).status_code == 200
    assert me(client).status_code == 200


def test_refresh_requires_cookie(client: TestClient) -> None:
    response = client.post(f"{AUTH}/refresh")
    assert response.status_code == 401
    assert error_code(response) == "session_expired"


def test_expired_refresh_token_rejected(client: TestClient, db: Session) -> None:
    register(client)
    db.execute(update(RefreshToken).values(expires_at=datetime.now(UTC) - timedelta(seconds=1)))
    db.commit()
    response = client.post(f"{AUTH}/refresh")
    assert response.status_code == 401
    assert error_code(response) == "session_expired"
    assert client.cookies.get(REFRESH_COOKIE) is None
    assert client.cookies.get(SESSION_HINT_COOKIE) is None


# --- Logout ------------------------------------------------------------------------------


def test_logout_ends_session_immediately(client: TestClient, make_client: ClientFactory) -> None:
    register(client)
    access, refresh = cookie(client, ACCESS_COOKIE), cookie(client, REFRESH_COOKIE)

    response = client.post(f"{AUTH}/logout")
    assert response.status_code == 204
    assert client.cookies.get(ACCESS_COOKIE) is None
    assert client.cookies.get(REFRESH_COOKIE) is None
    assert client.cookies.get(SESSION_HINT_COOKIE) is None

    # Copies of the old cookies no longer work.
    assert me(with_cookies(make_client, access=access)).status_code == 401
    assert with_cookies(make_client, refresh=refresh).post(f"{AUTH}/refresh").status_code == 401


def test_logout_with_only_refresh_cookie(client: TestClient, make_client: ClientFactory) -> None:
    register(client)
    access, refresh = cookie(client, ACCESS_COOKIE), cookie(client, REFRESH_COOKIE)
    assert with_cookies(make_client, refresh=refresh).post(f"{AUTH}/logout").status_code == 204
    assert me(with_cookies(make_client, access=access)).status_code == 401


def test_logout_without_session_is_harmless(client: TestClient) -> None:
    assert client.post(f"{AUTH}/logout").status_code == 204


def test_sessions_are_independent(client: TestClient, make_client: ClientFactory) -> None:
    register(client)
    laptop = make_client()
    assert login(laptop).status_code == 200
    client.post(f"{AUTH}/logout")
    assert me(laptop).status_code == 200


def test_logout_all_ends_every_session(client: TestClient, make_client: ClientFactory) -> None:
    register(client)
    laptop = make_client()
    login(laptop)
    assert client.post(f"{AUTH}/logout-all").status_code == 204
    assert me(client).status_code == 401
    assert me(laptop).status_code == 401
    assert laptop.post(f"{AUTH}/refresh").status_code == 401


def test_logout_all_requires_authentication(client: TestClient) -> None:
    assert client.post(f"{AUTH}/logout-all").status_code == 401
