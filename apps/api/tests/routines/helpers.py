import uuid
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.modules.users.models import User
from tests.auth.helpers import register
from tests.factories import make_subscription

ROUTINES = "/api/v1/routines"
ACTIVITIES = "/api/v1/activities"
ENTITLEMENTS = "/api/v1/users/me/entitlements"


def signed_in(client: TestClient, email: str = "claire@example.com") -> uuid.UUID:
    """Register (which signs the client in) and return the user id."""
    return uuid.UUID(register(client, email=email).json()["id"])


def make_premium(db: Session, user_id: uuid.UUID) -> None:
    user = db.get(User, user_id)
    assert user is not None
    make_subscription(db, user)


def create_routine(
    client: TestClient, name: str = "Personal Development", **extra: Any
) -> dict[str, Any]:
    response = client.post(ROUTINES, json={"name": name} | extra)
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def create_activity(
    client: TestClient,
    routine_id: str,
    name: str = "Read",
    recurrence: dict[str, Any] | None = None,
    **extra: Any,
) -> dict[str, Any]:
    body = {"name": name, "recurrence": recurrence or {"type": "daily"}} | extra
    response = client.post(f"{ROUTINES}/{routine_id}/activities", json=body)
    assert response.status_code == 201, response.text
    created: dict[str, Any] = response.json()
    return created
