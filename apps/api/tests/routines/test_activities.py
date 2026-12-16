from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.modules.routine_activities.models import RoutineActivity
from tests.auth.helpers import error_code
from tests.routines.helpers import (
    ACTIVITIES,
    ROUTINES,
    create_activity,
    create_routine,
    make_premium,
    signed_in,
)


@pytest.mark.parametrize(
    ("recurrence", "stored"),
    [
        ({"type": "daily"}, {"type": "daily"}),
        ({"type": "weekdays", "weekdays": [6, 1, 3]}, {"type": "weekdays", "weekdays": [1, 3, 6]}),
        (
            {"type": "times_per_week", "target_count": 3},
            {"type": "times_per_week", "target_count": 3},
        ),
        ({"type": "weekly"}, {"type": "weekly", "interval": 1}),
        ({"type": "monthly", "interval": 1}, {"type": "monthly", "interval": 1}),
    ],
)
def test_create_activity_with_each_recurrence(
    client: TestClient, db: Session, recurrence: dict[str, Any], stored: dict[str, Any]
) -> None:
    signed_in(client)
    routine = create_routine(client)
    activity = create_activity(client, routine["id"], "Gym", recurrence, icon="dumbbell")
    assert activity["recurrence"] == stored
    assert activity["icon"] == "dumbbell"
    assert activity["is_active"] is True

    row = db.get_one(RoutineActivity, activity["id"])
    assert row.recurrence_type == stored["type"]
    assert row.recurrence_config == {k: v for k, v in stored.items() if k != "type"}


@pytest.mark.parametrize(
    "recurrence",
    [
        None,
        {},
        {"type": "custom"},
        {"type": "hourly"},
        {"type": "daily", "weekdays": [1]},
        {"type": "weekdays"},
        {"type": "weekdays", "weekdays": []},
        {"type": "weekdays", "weekdays": [0]},
        {"type": "weekdays", "weekdays": [8]},
        {"type": "weekdays", "weekdays": [1, 1]},
        {"type": "weekdays", "weekdays": ["1"]},
        {"type": "times_per_week"},
        {"type": "times_per_week", "target_count": 0},
        {"type": "times_per_week", "target_count": 8},
        {"type": "times_per_week", "target_count": True},
        {"type": "weekly", "interval": 2},
        {"type": "monthly", "interval": 0},
    ],
)
def test_invalid_recurrence_is_rejected(
    client: TestClient, recurrence: dict[str, Any] | None
) -> None:
    signed_in(client)
    routine = create_routine(client)
    response = client.post(
        f"{ROUTINES}/{routine['id']}/activities", json={"name": "Gym", "recurrence": recurrence}
    )
    assert response.status_code == 422, recurrence
    assert error_code(response) == "validation_error"


@pytest.mark.parametrize(
    "body",
    [
        {"name": "", "recurrence": {"type": "daily"}},
        {"name": "x" * 201, "recurrence": {"type": "daily"}},
        {"name": "Read", "recurrence": {"type": "daily"}, "icon": "Book Open"},
        {"name": "Read", "recurrence": {"type": "daily"}, "completed": True},
    ],
)
def test_activity_field_validation(client: TestClient, body: dict[str, Any]) -> None:
    signed_in(client)
    routine = create_routine(client)
    response = client.post(f"{ROUTINES}/{routine['id']}/activities", json=body)
    assert response.status_code == 422, body


def test_unlimited_activities_on_free(client: TestClient) -> None:
    signed_in(client)
    routine = create_routine(client)
    for index in range(25):
        create_activity(client, routine["id"], f"Activity {index}")
    assert len(client.get(f"{ROUTINES}/{routine['id']}/activities").json()) == 25


def test_update_activity_fields(client: TestClient) -> None:
    signed_in(client)
    routine = create_routine(client)
    activity = create_activity(client, routine["id"], "Gym", description="Leg day")
    response = client.patch(
        f"{ACTIVITIES}/{activity['id']}",
        json={
            "name": "Gym session",
            "recurrence": {"type": "times_per_week", "target_count": 3},
            "description": None,
            "icon": "dumbbell",
            "is_active": False,
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["name"] == "Gym session"
    assert body["recurrence"] == {"type": "times_per_week", "target_count": 3}
    assert body["description"] is None
    assert body["icon"] == "dumbbell"
    assert body["is_active"] is False


def test_update_validation(client: TestClient) -> None:
    signed_in(client)
    routine = create_routine(client)
    activity = create_activity(client, routine["id"])
    for body in (
        {},
        {"name": None},
        {"recurrence": None},
        {"is_active": None},
        {"recurrence": {"type": "x"}},
    ):
        response = client.patch(f"{ACTIVITIES}/{activity['id']}", json=body)
        assert response.status_code == 422, body


def test_pause_keeps_activity_listed(client: TestClient) -> None:
    signed_in(client)
    routine = create_routine(client)
    activity = create_activity(client, routine["id"])
    client.patch(f"{ACTIVITIES}/{activity['id']}", json={"is_active": False})
    listed = client.get(f"{ROUTINES}/{routine['id']}/activities").json()
    assert [(a["id"], a["is_active"]) for a in listed] == [(activity["id"], False)]


def test_create_paused(client: TestClient) -> None:
    signed_in(client)
    routine = create_routine(client)
    assert create_activity(client, routine["id"], is_active=False)["is_active"] is False


def test_archive_and_restore_activity(client: TestClient) -> None:
    signed_in(client)
    routine = create_routine(client)
    keep = create_activity(client, routine["id"], "Read")
    gone = create_activity(client, routine["id"], "Journal")

    archived = client.post(f"{ACTIVITIES}/{gone['id']}/archive")
    assert archived.json()["archived_at"] is not None
    listed = client.get(f"{ROUTINES}/{routine['id']}/activities").json()
    assert [a["id"] for a in listed] == [keep["id"]]
    everything = client.get(
        f"{ROUTINES}/{routine['id']}/activities", params={"include_archived": True}
    ).json()
    assert [a["id"] for a in everything] == [keep["id"], gone["id"]]

    restored = client.post(f"{ACTIVITIES}/{gone['id']}/restore")
    assert restored.json()["archived_at"] is None


def test_cannot_restore_activity_into_archived_routine(client: TestClient) -> None:
    signed_in(client)
    routine = create_routine(client)
    activity = create_activity(client, routine["id"])
    client.post(f"{ACTIVITIES}/{activity['id']}/archive")
    client.post(f"{ROUTINES}/{routine['id']}/archive")
    response = client.post(f"{ACTIVITIES}/{activity['id']}/restore")
    assert response.status_code == 409
    assert error_code(response) == "routine_archived"


def test_delete_untracked_activity(client: TestClient) -> None:
    signed_in(client)
    routine = create_routine(client)
    activity = create_activity(client, routine["id"])
    assert client.delete(f"{ACTIVITIES}/{activity['id']}").status_code == 204
    assert client.get(f"{ACTIVITIES}/{activity['id']}").status_code == 404


def test_activity_with_history_can_only_be_archived(client: TestClient) -> None:
    signed_in(client)
    routine = create_routine(client)
    activity = create_activity(client, routine["id"])
    completed = client.post(f"{ACTIVITIES}/{activity['id']}/complete")
    assert completed.status_code == 200
    # Undoing doesn't erase history: the completion row is kept, marked undone.
    assert client.post(f"{ACTIVITIES}/{activity['id']}/reopen").status_code == 200

    response = client.delete(f"{ACTIVITIES}/{activity['id']}")
    assert response.status_code == 409
    assert error_code(response) == "activity_has_history"
    # Editing the definition keeps the history row intact.
    edit = client.patch(
        f"{ACTIVITIES}/{activity['id']}", json={"recurrence": {"type": "weekdays", "weekdays": [1]}}
    )
    assert edit.status_code == 200
    assert client.post(f"{ACTIVITIES}/{activity['id']}/archive").status_code == 200


def test_reorder_activities(client: TestClient) -> None:
    signed_in(client)
    routine = create_routine(client)
    a, b, c = (create_activity(client, routine["id"], name)["id"] for name in ("A", "B", "C"))
    response = client.put(f"{ROUTINES}/{routine['id']}/activities/order", json={"ids": [b, c, a]})
    assert response.status_code == 200
    assert [x["id"] for x in response.json()] == [b, c, a]
    listed = client.get(f"{ROUTINES}/{routine['id']}/activities").json()
    assert [x["id"] for x in listed] == [b, c, a]

    bad = client.put(f"{ROUTINES}/{routine['id']}/activities/order", json={"ids": [a, b]})
    assert bad.status_code == 422
    assert error_code(bad) == "invalid_order"


def test_reorder_ignores_archived_activities(client: TestClient) -> None:
    signed_in(client)
    routine = create_routine(client)
    a, b, c = (create_activity(client, routine["id"], name)["id"] for name in ("A", "B", "C"))
    client.post(f"{ACTIVITIES}/{b}/archive")
    response = client.put(f"{ROUTINES}/{routine['id']}/activities/order", json={"ids": [c, a]})
    assert [x["id"] for x in response.json()] == [c, a]


def test_move_activity_to_another_routine(client: TestClient, db: Session) -> None:
    make_premium(db, signed_in(client))
    home = create_routine(client, "Home")
    gym = create_routine(client, "Fitness")
    create_activity(client, gym["id"], "Run")
    activity = create_activity(client, home["id"], "Swim")

    moved = client.patch(f"{ACTIVITIES}/{activity['id']}", json={"routine_id": gym["id"]})
    assert moved.status_code == 200
    assert moved.json()["routine_id"] == gym["id"]
    names = [a["name"] for a in client.get(f"{ROUTINES}/{gym['id']}/activities").json()]
    assert names == ["Run", "Swim"]

    client.post(f"{ROUTINES}/{home['id']}/archive")
    back = client.patch(f"{ACTIVITIES}/{activity['id']}", json={"routine_id": home["id"]})
    assert back.status_code == 409
    assert error_code(back) == "routine_archived"
