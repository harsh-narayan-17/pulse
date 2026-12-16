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


def test_create_and_list_routine(client: TestClient) -> None:
    signed_in(client)
    created = create_routine(client, "  Personal Development  ", description="Growth")
    assert created["name"] == "Personal Development"
    assert created["description"] == "Growth"
    assert created["archived_at"] is None
    assert created["activities"] == []

    page = client.get(ROUTINES).json()
    assert page["total"] == 1
    assert [r["id"] for r in page["items"]] == [created["id"]]


def test_list_includes_activities_in_order(client: TestClient) -> None:
    signed_in(client)
    routine = create_routine(client)
    first = create_activity(client, routine["id"], "Read")
    second = create_activity(client, routine["id"], "Journal")
    items = client.get(ROUTINES).json()["items"]
    assert [a["id"] for a in items[0]["activities"]] == [first["id"], second["id"]]


def test_update_routine(client: TestClient) -> None:
    signed_in(client)
    routine = create_routine(client, description="Growth")
    response = client.patch(f"{ROUTINES}/{routine['id']}", json={"name": "Mornings"})
    assert response.status_code == 200
    assert response.json()["name"] == "Mornings"
    assert response.json()["description"] == "Growth"

    cleared = client.patch(f"{ROUTINES}/{routine['id']}", json={"description": ""})
    assert cleared.json()["description"] is None


def test_routine_validation(client: TestClient) -> None:
    signed_in(client)
    for body in (
        {},
        {"name": ""},
        {"name": "   "},
        {"name": "x" * 101},
        {"name": "A", "color": "red"},
    ):
        response = client.post(ROUTINES, json=body)
        assert response.status_code == 422, body
    routine = create_routine(client)
    patches: list[dict[str, str | None]] = [{}, {"name": None}, {"name": ""}]
    for patch in patches:
        response = client.patch(f"{ROUTINES}/{routine['id']}", json=patch)
        assert response.status_code == 422, patch


def test_free_plan_allows_one_active_routine(client: TestClient) -> None:
    signed_in(client)
    create_routine(client)
    response = client.post(ROUTINES, json={"name": "Fitness"})
    assert response.status_code == 403
    assert error_code(response) == "plan_limit_reached"
    assert response.json()["error"]["details"] == {"feature": "multiple_routines", "limit": 1}


def test_archived_routines_do_not_count_as_active(client: TestClient) -> None:
    signed_in(client)
    first = create_routine(client, "Personal Development")
    assert client.post(f"{ROUTINES}/{first['id']}/archive").status_code == 200
    second = create_routine(client, "Fitness")

    # Restoring the first would make two active routines on Free.
    response = client.post(f"{ROUTINES}/{first['id']}/restore")
    assert response.status_code == 403
    assert error_code(response) == "plan_limit_reached"

    client.post(f"{ROUTINES}/{second['id']}/archive")
    restored = client.post(f"{ROUTINES}/{first['id']}/restore")
    assert restored.status_code == 200
    assert restored.json()["archived_at"] is None


def test_premium_allows_multiple_routines(client: TestClient, db: Session) -> None:
    make_premium(db, signed_in(client))
    for name in ("Personal Development", "Fitness", "Health"):
        create_routine(client, name)
    assert client.get(ROUTINES).json()["total"] == 3


def test_archive_hides_routine_and_keeps_activities(client: TestClient) -> None:
    signed_in(client)
    routine = create_routine(client)
    activity = create_activity(client, routine["id"])
    archived = client.post(f"{ROUTINES}/{routine['id']}/archive")
    assert archived.json()["archived_at"] is not None
    # Archiving twice is harmless.
    again = client.post(f"{ROUTINES}/{routine['id']}/archive")
    assert again.json()["archived_at"] == archived.json()["archived_at"]

    assert client.get(ROUTINES).json()["items"] == []
    with_archived = client.get(ROUTINES, params={"include_archived": True}).json()["items"]
    assert [r["id"] for r in with_archived] == [routine["id"]]
    assert [a["id"] for a in with_archived[0]["activities"]] == [activity["id"]]


def test_archived_routine_rejects_new_activities(client: TestClient) -> None:
    signed_in(client)
    routine = create_routine(client)
    client.post(f"{ROUTINES}/{routine['id']}/archive")
    response = client.post(
        f"{ROUTINES}/{routine['id']}/activities",
        json={"name": "Read", "recurrence": {"type": "daily"}},
    )
    assert response.status_code == 409
    assert error_code(response) == "routine_archived"


def test_delete_untracked_routine_removes_it_and_its_activities(
    client: TestClient, db: Session
) -> None:
    signed_in(client)
    routine = create_routine(client)
    create_activity(client, routine["id"])
    assert client.delete(f"{ROUTINES}/{routine['id']}").status_code == 204
    assert client.get(f"{ROUTINES}/{routine['id']}").status_code == 404
    assert db.query(RoutineActivity).count() == 0


def test_routine_with_history_can_only_be_archived(client: TestClient) -> None:
    signed_in(client)
    routine = create_routine(client)
    activity = create_activity(client, routine["id"])
    completed = client.post(f"{ACTIVITIES}/{activity['id']}/complete")
    assert completed.status_code == 200
    # Undoing doesn't erase history: the completion row is kept, marked undone.
    assert client.post(f"{ACTIVITIES}/{activity['id']}/reopen").status_code == 200

    response = client.delete(f"{ROUTINES}/{routine['id']}")
    assert response.status_code == 409
    assert error_code(response) == "routine_has_history"
    assert client.get(f"{ROUTINES}/{routine['id']}").status_code == 200


def test_reorder_routines(client: TestClient, db: Session) -> None:
    make_premium(db, signed_in(client))
    a, b, c = (create_routine(client, name)["id"] for name in ("A", "B", "C"))
    response = client.put(f"{ROUTINES}/order", json={"ids": [c, a, b]})
    assert response.status_code == 200
    assert [r["id"] for r in response.json()] == [c, a, b]
    assert [r["id"] for r in client.get(ROUTINES).json()["items"]] == [c, a, b]


def test_reorder_requires_every_routine_once(client: TestClient, db: Session) -> None:
    make_premium(db, signed_in(client))
    a, b = (create_routine(client, name)["id"] for name in ("A", "B"))
    for ids in ([a], [a, a], [a, b, a], [a, "00000000-0000-0000-0000-000000000000"]):
        response = client.put(f"{ROUTINES}/order", json={"ids": ids})
        assert response.status_code == 422, ids
        assert error_code(response) == "invalid_order"


def test_restored_routine_goes_to_the_end(client: TestClient, db: Session) -> None:
    make_premium(db, signed_in(client))
    a, b = (create_routine(client, name)["id"] for name in ("A", "B"))
    client.post(f"{ROUTINES}/{a}/archive")
    client.post(f"{ROUTINES}/{a}/restore")
    assert [r["id"] for r in client.get(ROUTINES).json()["items"]] == [b, a]


def test_list_is_paginated(client: TestClient, db: Session) -> None:
    make_premium(db, signed_in(client))
    for name in ("A", "B", "C"):
        create_routine(client, name)
    page = client.get(ROUTINES, params={"limit": 2, "offset": 1}).json()
    assert page["total"] == 3
    assert [r["name"] for r in page["items"]] == ["B", "C"]
