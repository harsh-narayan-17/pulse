"""N+1 guard: list and dashboard endpoints run the same number of SQL statements
whether the user has a little data or a lot."""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, event

from tests.auth.helpers import register
from tests.clock import Clock

ENDPOINTS = [
    "/api/v1/today",
    "/api/v1/routines",
    "/api/v1/routines/agenda",
    "/api/v1/tasks",
    "/api/v1/tasks?bucket=today",
    "/api/v1/statistics",
    "/api/v1/statistics?range=month",
    "/api/v1/statistics/summary",
    "/api/v1/users/me/entitlements",
]


@contextmanager
def count_queries(engine: Engine) -> Iterator[list[str]]:
    statements: list[str] = []

    def record(*args: Any) -> None:
        statements.append(args[2])

    event.listen(engine, "before_cursor_execute", record)
    try:
        yield statements
    finally:
        event.remove(engine, "before_cursor_execute", record)


def seed(client: TestClient, size: int) -> None:
    for r in range(size):
        routine = client.post("/api/v1/routines", json={"name": f"Routine {r}"}).json()
        for a in range(size):
            activity = client.post(
                f"/api/v1/routines/{routine['id']}/activities",
                json={"name": f"Activity {a}", "recurrence": {"type": "daily"}},
            ).json()
            client.post(f"/api/v1/activities/{activity['id']}/complete")
    for t in range(size * 3):
        task = client.post("/api/v1/tasks", json={"title": f"Task {t}", "schedule": "today"})
        if t % 2:
            client.post(f"/api/v1/tasks/{task.json()['id']}/complete")


def queries_per_endpoint(client: TestClient, engine: Engine) -> dict[str, int]:
    counts = {}
    for path in ENDPOINTS:
        client.get(path)  # warm-up: first read of the day may write the schedule
        with count_queries(engine) as statements:
            assert client.get(path).status_code == 200, path
        counts[path] = len(statements)
    return counts


@pytest.fixture
def premium(
    client: TestClient, make_client: Callable[[], TestClient], clock: Clock
) -> Callable[[str], TestClient]:
    def make(email: str) -> TestClient:
        c = make_client()
        register(c, email=email)
        c.put("/api/v1/users/me/plan", json={"plan": "premium"})
        return c

    return make


def test_query_count_does_not_grow_with_data(
    premium: Callable[[str], TestClient], engine: Engine
) -> None:
    small, large = premium("small@example.com"), premium("large@example.com")
    seed(small, 1)
    seed(large, 4)  # 4 routines x 4 activities, 12 tasks
    small_counts = queries_per_endpoint(small, engine)
    large_counts = queries_per_endpoint(large, engine)
    assert min(small_counts.values()) > 0  # the counter sees the app's queries
    assert large_counts == small_counts
    # And stays small in absolute terms.
    assert max(large_counts.values()) <= 15, large_counts
