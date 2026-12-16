"""Every routine/activity operation is scoped to its owner; others get 404."""

from collections.abc import Callable

from fastapi.testclient import TestClient

from tests.routines.helpers import (
    ACTIVITIES,
    ROUTINES,
    create_activity,
    create_routine,
    signed_in,
)


def test_other_users_cannot_see_or_change_routines(
    client: TestClient, make_client: Callable[[], TestClient]
) -> None:
    signed_in(client, "owner@example.com")
    routine = create_routine(client)
    activity = create_activity(client, routine["id"])
    rid, aid = routine["id"], activity["id"]

    intruder = make_client()
    signed_in(intruder, "intruder@example.com")
    own = create_routine(intruder, "Mine")

    assert intruder.get(ROUTINES).json()["items"] == [own]
    attempts = [
        intruder.get(f"{ROUTINES}/{rid}"),
        intruder.patch(f"{ROUTINES}/{rid}", json={"name": "Hacked"}),
        intruder.post(f"{ROUTINES}/{rid}/archive"),
        intruder.post(f"{ROUTINES}/{rid}/restore"),
        intruder.delete(f"{ROUTINES}/{rid}"),
        intruder.get(f"{ROUTINES}/{rid}/activities"),
        intruder.post(
            f"{ROUTINES}/{rid}/activities", json={"name": "x", "recurrence": {"type": "daily"}}
        ),
        intruder.put(f"{ROUTINES}/{rid}/activities/order", json={"ids": [aid]}),
        intruder.get(f"{ACTIVITIES}/{aid}"),
        intruder.patch(f"{ACTIVITIES}/{aid}", json={"name": "Hacked"}),
        intruder.post(f"{ACTIVITIES}/{aid}/archive"),
        intruder.post(f"{ACTIVITIES}/{aid}/restore"),
        intruder.delete(f"{ACTIVITIES}/{aid}"),
        # Moving one's own activity into someone else's routine.
        intruder.patch(
            f"{ACTIVITIES}/{create_activity(intruder, own['id'])['id']}", json={"routine_id": rid}
        ),
    ]
    assert [r.status_code for r in attempts] == [404] * len(attempts)

    # Another user's ids in a reorder request are not "every routine once".
    assert intruder.put(f"{ROUTINES}/order", json={"ids": [own["id"], rid]}).status_code == 422

    # Nothing changed for the owner.
    owner_view = client.get(f"{ROUTINES}/{rid}").json()
    assert owner_view["name"] == "Personal Development"
    assert owner_view["archived_at"] is None
    assert [a["id"] for a in owner_view["activities"]] == [aid]


def test_routes_require_authentication(client: TestClient) -> None:
    fake = "00000000-0000-0000-0000-000000000000"
    responses = [
        client.get(ROUTINES),
        client.post(ROUTINES, json={"name": "x"}),
        client.patch(f"{ROUTINES}/{fake}", json={"name": "x"}),
        client.get(f"{ACTIVITIES}/{fake}"),
        client.get("/api/v1/users/me/entitlements"),
    ]
    assert [r.status_code for r in responses] == [401] * len(responses)
