import uuid

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.common.ownership import get_owned_or_404
from app.core.exceptions import NotFoundError
from app.modules.routines.models import Routine
from tests.auth.helpers import error_code, me, register
from tests.factories import make_routine, make_user

ME = "/api/v1/users/me"


def test_get_profile(client: TestClient) -> None:
    register(client)
    body = me(client).json()
    assert set(body) == {"id", "name", "email", "timezone", "email_verified", "created_at"}


def test_update_name_and_timezone(client: TestClient) -> None:
    register(client)
    response = client.patch(ME, json={"name": "  Claire B.  ", "timezone": "America/New_York"})
    assert response.status_code == 200
    assert response.json()["name"] == "Claire B."
    assert response.json()["timezone"] == "America/New_York"
    assert me(client).json()["timezone"] == "America/New_York"


def test_profile_update_validation(client: TestClient) -> None:
    register(client)
    for body in ({}, {"timezone": "Not/AZone"}, {"name": ""}, {"email": "x@example.com"}):
        response = client.patch(ME, json=body)
        assert response.status_code == 422, body
        assert error_code(response) == "validation_error"


def test_profile_requires_authentication(client: TestClient) -> None:
    assert client.patch(ME, json={"name": "x"}).status_code == 401


def test_ownership_helper_hides_other_users_rows(db: Session) -> None:
    owner, stranger = make_user(db), make_user(db)
    routine = make_routine(db, owner)
    assert get_owned_or_404(db, Routine, routine.id, owner.id) is routine
    for user_id, resource_id in ((stranger.id, routine.id), (owner.id, uuid.uuid4())):
        try:
            get_owned_or_404(db, Routine, resource_id, user_id)
        except NotFoundError:
            continue
        raise AssertionError("expected NotFoundError")
