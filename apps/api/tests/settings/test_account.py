"""Account settings: password change, account deletion, and timezone changes."""

import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.email import memory_sender
from app.modules.auth.cookies import ACCESS_COOKIE, REFRESH_COOKIE, SESSION_HINT_COOKIE
from app.modules.auth.models import RefreshToken, UserToken
from app.modules.routine_activities.models import RoutineActivity
from app.modules.routine_execution.models import RoutineCompletion, RoutineOccurrence
from app.modules.routines.models import Routine
from app.modules.subscriptions.models import Subscription
from app.modules.tasks.models import Task, TaskEvent
from app.modules.users.models import User
from tests.auth.helpers import PASSWORD, error_code, login, me, register
from tests.clock import Clock
from tests.routines.helpers import create_activity, create_routine

CHANGE = "/api/v1/auth/password/change"
ME = "/api/v1/users/me"
NEW_PASSWORD = "a brand new passphrase"


def change(client: TestClient, current: str = PASSWORD, new: str = NEW_PASSWORD) -> Any:
    return client.post(CHANGE, json={"current_password": current, "new_password": new})


def delete_me(client: TestClient, password: str = PASSWORD) -> Any:
    return client.request("DELETE", ME, json={"password": password})


# --- password change -----------------------------------------------------------------


def test_change_password_keeps_this_session_and_ends_the_others(
    client: TestClient, make_client: Any
) -> None:
    register(client)
    phone = make_client()
    assert login(phone).status_code == 200

    assert change(client).status_code == 204
    assert me(client).status_code == 200
    assert error_code(me(phone)) == "session_revoked"
    assert login(make_client()).status_code == 401
    assert login(make_client(), password=NEW_PASSWORD).status_code == 200
    # This browser can still refresh its session.
    assert client.post("/api/v1/auth/refresh").status_code == 204

    (email,) = [m for m in memory_sender.outbox if "password was changed" in m.subject]
    assert email.to == "claire@example.com"


def test_wrong_current_password_changes_nothing(client: TestClient, make_client: Any) -> None:
    register(client)
    response = change(client, current="not my password")
    assert response.status_code == 400
    assert error_code(response) == "invalid_password"
    assert login(make_client()).status_code == 200


def test_new_password_must_differ_and_meet_the_policy(client: TestClient) -> None:
    register(client)
    assert error_code(change(client, new=PASSWORD)) == "password_unchanged"
    short = change(client, new="short")
    assert short.status_code == 422
    assert short.json()["error"]["details"][0]["loc"][-1] == "new_password"


def test_change_password_requires_sign_in(client: TestClient) -> None:
    assert change(client).status_code == 401


def test_change_password_is_rate_limited(client: TestClient) -> None:
    register(client)
    for _ in range(5):
        assert change(client, current="wrong password").status_code == 400
    assert change(client, current="wrong password").status_code == 429


# --- account deletion ----------------------------------------------------------------

OWNED = (
    Routine,
    RoutineActivity,
    RoutineOccurrence,
    RoutineCompletion,
    Task,
    TaskEvent,
    Subscription,
    RefreshToken,
    UserToken,
)


def counts(db: Session, user_id: uuid.UUID) -> dict[str, int]:
    return {
        model.__tablename__: db.scalar(
            select(func.count()).select_from(model).where(model.user_id == user_id)
        )
        or 0
        for model in OWNED
    }


def seed_everything(client: TestClient) -> None:
    client.put(f"{ME}/plan", json={"plan": "premium"})
    routine = create_routine(client)
    activity = create_activity(client, routine["id"], "Read")
    assert client.post(f"/api/v1/activities/{activity['id']}/complete").status_code == 200
    task = client.post("/api/v1/tasks", json={"title": "Pay rent", "schedule": "today"}).json()
    client.post(f"/api/v1/tasks/{task['id']}/complete")


def test_delete_account_removes_all_data(
    client: TestClient, make_client: Any, db: Session, clock: Clock
) -> None:
    user_id = uuid.UUID(register(client).json()["id"])
    seed_everything(client)
    other = make_client()
    other_id = uuid.UUID(register(other, email="other@example.com").json()["id"])
    seed_everything(other)
    before = counts(db, user_id)
    other_before = counts(db, other_id)
    assert all(before.values()) and all(other_before.values()), (before, other_before)

    response = delete_me(client)
    assert response.status_code == 204
    # The session cookies (and the signed-in hint) are cleared in the response.
    cleared = response.headers.get_list("set-cookie")
    assert {c.split("=")[0] for c in cleared} == {
        ACCESS_COOKIE,
        REFRESH_COOKIE,
        SESSION_HINT_COOKIE,
    }
    assert all("Max-Age=0" in c for c in cleared)
    db.expire_all()
    assert db.get(User, user_id) is None
    assert counts(db, user_id) == dict.fromkeys(before, 0)
    # Nobody else is affected.
    assert counts(db, other_id) == other_before

    assert me(client).status_code == 401
    assert login(make_client()).status_code == 401
    # The email address is free again.
    register(make_client())


def test_delete_account_needs_the_password(client: TestClient, db: Session) -> None:
    user_id = uuid.UUID(register(client).json()["id"])
    response = delete_me(client, password="not my password")
    assert response.status_code == 400
    assert error_code(response) == "invalid_password"
    assert db.get(User, user_id) is not None
    assert me(client).status_code == 200


def test_delete_account_requires_sign_in(client: TestClient) -> None:
    assert delete_me(client).status_code == 401


# --- timezone ------------------------------------------------------------------------


@pytest.fixture
def kolkata(client: TestClient, clock: Clock) -> TestClient:
    register(client)  # Asia/Kolkata; the clock is Mon 4 Jan 2027, 12:00 there
    return client


def test_timezone_change_moves_today_but_not_history(kolkata: TestClient, db: Session) -> None:
    routine = create_routine(kolkata)
    activity = create_activity(kolkata, routine["id"], "Read")
    kolkata.post(f"/api/v1/activities/{activity['id']}/complete")
    timed = kolkata.post(
        "/api/v1/tasks", json={"title": "Call", "due_date": "2027-01-05", "due_time": "09:00"}
    ).json()
    dated = kolkata.post("/api/v1/tasks", json={"title": "Bins", "due_date": "2027-01-05"}).json()
    assert kolkata.get("/api/v1/today").json()["date"] == "2027-01-04"

    response = kolkata.patch(ME, json={"timezone": "America/Los_Angeles"})
    assert response.status_code == 200

    # It's still Sunday evening in Los Angeles: "today" follows the new timezone.
    assert kolkata.get("/api/v1/today").json()["date"] == "2027-01-03"
    # The recorded completion keeps its local date; nothing is rewritten.
    (completion,) = db.scalars(select(RoutineCompletion)).all()
    assert str(completion.completion_date) == "2027-01-04"
    # A timed deadline is an instant: shown in the new local time (09:00 IST = 19:30 PT
    # the evening before). A date-only deadline keeps its calendar date.
    moved = kolkata.get(f"/api/v1/tasks/{timed['id']}").json()
    assert (moved["due_date"], moved["due_time"]) == ("2027-01-04", "19:30")
    assert moved["due_at"] == timed["due_at"]
    assert kolkata.get(f"/api/v1/tasks/{dated['id']}").json()["due_date"] == "2027-01-05"


def test_invalid_timezone_is_rejected(kolkata: TestClient) -> None:
    response = kolkata.patch(ME, json={"timezone": "Mars/Olympus"})
    assert response.status_code == 422
