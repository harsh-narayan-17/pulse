"""Access-control sweep over every route in the OpenAPI schema.

1. Every route except the public ones rejects a signed-out caller with 401.
2. A second user can't read or change the first user's routine, activity or task
   through any route: each attempt gets 404 (or 422 for id lists in a body), and the
   first user's data is unchanged afterwards.

New routes are picked up automatically. A route that takes an id must have a valid
request body listed in BODIES, so the ownership check is reached (not a 422 for a
malformed body); the test fails until one is added.
"""

import uuid
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from tests.auth.helpers import register
from tests.clock import Clock

PUBLIC = {
    ("GET", "/health"),
    ("GET", "/health/ready"),
    ("POST", "/api/v1/auth/register"),
    ("POST", "/api/v1/auth/login"),
    ("POST", "/api/v1/auth/refresh"),
    ("POST", "/api/v1/auth/logout"),
    ("POST", "/api/v1/auth/verify-email"),
    ("POST", "/api/v1/auth/password-reset/request"),
    ("POST", "/api/v1/auth/password-reset/confirm"),
}

# Valid bodies for routes that act on someone's resource, so the request gets as far
# as the ownership check.
BODIES: dict[tuple[str, str], Any] = {
    ("PATCH", "/api/v1/routines/{routine_id}"): {"name": "Hijacked"},
    ("POST", "/api/v1/routines/{routine_id}/activities"): {
        "name": "Planted",
        "recurrence": {"type": "daily"},
    },
    ("PUT", "/api/v1/routines/{routine_id}/activities/order"): {"ids": ["{activity_id}"]},
    ("PATCH", "/api/v1/activities/{activity_id}"): {"name": "Hijacked"},
    ("POST", "/api/v1/activities/{activity_id}/complete"): {},
    ("POST", "/api/v1/activities/{activity_id}/reopen"): {},
    ("PATCH", "/api/v1/tasks/{task_id}"): {"title": "Hijacked"},
    ("PUT", "/api/v1/routines/order"): {"ids": ["{routine_id}"]},
    ("PUT", "/api/v1/tasks/order"): {"ids": ["{task_id}"]},
}


def routes(app: FastAPI) -> list[tuple[str, str]]:
    return [
        (method.upper(), path)
        for path, operations in app.openapi()["paths"].items()
        for method in operations
    ]


def fill(value: Any, ids: dict[str, str]) -> Any:
    if isinstance(value, str):
        for name, id_ in ids.items():
            value = value.replace("{" + name + "}", id_)
        return value
    if isinstance(value, list):
        return [fill(v, ids) for v in value]
    if isinstance(value, dict):
        return {k: fill(v, ids) for k, v in value.items()}
    return value


def test_every_private_route_requires_sign_in(app: FastAPI, client: TestClient) -> None:
    private = [r for r in routes(app) if r not in PUBLIC]
    assert len(private) >= 40  # sanity: the schema was read
    random_ids = {name: str(uuid.uuid4()) for name in ("routine_id", "activity_id", "task_id")}
    failures = []
    for method, path in private:
        response = client.request(
            method, fill(path, random_ids), json=fill(BODIES.get((method, path), {}), random_ids)
        )
        if response.status_code != 401:
            failures.append((method, path, response.status_code))
    assert failures == []


def test_public_list_has_no_stale_entries(app: FastAPI) -> None:
    assert set(routes(app)) >= PUBLIC


@pytest.fixture
def victim(make_client: Any, clock: Clock) -> dict[str, Any]:
    client = make_client()
    register(client, email="victim@example.com")
    client.put("/api/v1/users/me/plan", json={"plan": "premium"})
    routine = client.post("/api/v1/routines", json={"name": "Private routine"}).json()
    activity = client.post(
        f"/api/v1/routines/{routine['id']}/activities",
        json={"name": "Private habit", "recurrence": {"type": "daily"}},
    ).json()
    assert client.post(f"/api/v1/activities/{activity['id']}/complete").status_code == 200
    task = client.post("/api/v1/tasks", json={"title": "Private task", "schedule": "today"}).json()
    return {
        "client": client,
        "ids": {"routine_id": routine["id"], "activity_id": activity["id"], "task_id": task["id"]},
    }


def snapshot(client: TestClient, ids: dict[str, str]) -> dict[str, Any]:
    """Everything the victim can see about their data (volatile fields dropped)."""

    def get(path: str) -> Any:
        response = client.get(path)
        assert response.status_code == 200, (path, response.text)
        return response.json()

    return {
        "routine": get(f"/api/v1/routines/{ids['routine_id']}"),
        "activities": get(f"/api/v1/routines/{ids['routine_id']}/activities"),
        "task": get(f"/api/v1/tasks/{ids['task_id']}"),
        "task_events": get(f"/api/v1/tasks/{ids['task_id']}/events"),
        "today": get("/api/v1/today"),
    }


def test_no_route_reaches_another_users_data(
    app: FastAPI, client: TestClient, victim: dict[str, Any]
) -> None:
    ids = victim["ids"]
    before = snapshot(victim["client"], ids)
    register(client, email="attacker@example.com")
    client.put("/api/v1/users/me/plan", json={"plan": "premium"})

    targeted = [
        (method, path)
        for method, path in routes(app)
        if any("{" + name + "}" in path for name in ids)
        or (method, path) in BODIES  # id lists in a body
    ]
    assert len(targeted) >= 25
    failures = []
    for method, path in targeted:
        if method in ("POST", "PUT", "PATCH") and (method, path) not in BODIES:
            # Action routes without a body (archive, complete, ...) are fine as {}.
            body: Any = None
        else:
            body = fill(BODIES.get((method, path)), ids)
        response = client.request(method, fill(path, ids), json=body)
        allowed = {404} if "{" in path else {404, 422}
        if response.status_code not in allowed:
            failures.append((method, path, response.status_code, response.text[:120]))
    assert failures == []
    assert snapshot(victim["client"], ids) == before

    # Lists and aggregates never include the victim's data either.
    for path in ("/api/v1/routines", "/api/v1/tasks", "/api/v1/today", "/api/v1/statistics"):
        body = client.get(path).text
        assert "Private" not in body, path
