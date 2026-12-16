"""GET /today: one call with today's routine activities, tasks, backlog, tomorrow's
count and the progress summary. The clock starts on Monday 4 Jan 2027, 12:00 in
Kolkata (the test user's timezone)."""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.auth.helpers import register
from tests.clock import Clock
from tests.routines.helpers import create_activity, create_routine

TODAY = "/api/v1/today"
TASKS = "/api/v1/tasks"
ACTIVITIES = "/api/v1/activities"


@pytest.fixture
def user(client: TestClient, clock: Clock) -> TestClient:
    register(client)
    return client


def today(client: TestClient) -> dict[str, Any]:
    response = client.get(TODAY)
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def task(client: TestClient, title: str, **fields: Any) -> dict[str, Any]:
    response = client.post(TASKS, json={"title": title} | fields)
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def activity_names(body: dict[str, Any]) -> list[str]:
    return [i["activity"]["name"] for r in body["routines"] for i in r["items"]]


def test_requires_sign_in(client: TestClient) -> None:
    assert client.get(TODAY).status_code == 401


def test_empty_day(user: TestClient) -> None:
    body = today(user)
    assert body["date"] == "2027-01-04"
    assert body["timezone"] == "Asia/Kolkata"
    assert (body["week_start"], body["week_end"]) == ("2027-01-04", "2027-01-10")
    assert body["routines"] == [] and body["tasks"] == [] and body["active_routines"] == []
    assert body["tomorrow"] == {"date": "2027-01-05", "pending": 0}
    assert body["summary"] == {
        "routines": {"total": 0, "completed": 0},
        "tasks": {"total": 0, "completed": 0, "backlog": 0},
    }


def test_shows_only_what_is_due_today(user: TestClient) -> None:
    routine = create_routine(user)
    create_activity(user, routine["id"], "Read")
    create_activity(user, routine["id"], "Gym", {"type": "times_per_week", "target_count": 3})
    create_activity(user, routine["id"], "Swim", {"type": "weekdays", "weekdays": [2]})  # Tue
    task(user, "Today task", schedule="today")
    task(user, "Tomorrow task", schedule="tomorrow")
    task(user, "Tomorrow, undated", bucket="tomorrow")
    task(user, "Someday task", schedule="someday")
    task(user, "Overdue", due_date="2027-01-01")

    body = today(user)
    assert activity_names(body) == ["Read", "Gym"]
    assert body["active_routines"] == [{"id": routine["id"], "name": routine["name"]}]
    assert [t["title"] for t in body["tasks"]] == ["Today task", "Overdue"]
    assert [t["is_backlog"] for t in body["tasks"]] == [False, True]
    assert body["tomorrow"]["pending"] == 2
    assert body["summary"]["tasks"] == {"total": 2, "completed": 0, "backlog": 1}


def test_weekly_progress_and_summary_follow_completions(user: TestClient) -> None:
    routine = create_routine(user)
    read = create_activity(user, routine["id"], "Read")
    gym = create_activity(user, routine["id"], "Gym", {"type": "times_per_week", "target_count": 3})
    t = task(user, "Call dentist", schedule="today")

    assert user.post(f"{ACTIVITIES}/{gym['id']}/complete").status_code == 200
    assert user.post(f"{TASKS}/{t['id']}/complete").status_code == 200
    body = today(user)
    gym_item = body["routines"][0]["items"][1]
    assert gym_item["occurrence"]["completed_count"] == 1
    assert gym_item["occurrence"]["target_count"] == 3
    assert gym_item["occurrence"]["completed_on_date"] is True
    # 1 of 3 this week: the weekly target isn't met yet, so it doesn't count as done.
    assert body["summary"]["routines"] == {"total": 2, "completed": 0}
    # A task finished today stays on Today and counts as done.
    assert body["tasks"][0]["status"] == "completed"
    assert body["summary"]["tasks"] == {"total": 1, "completed": 1, "backlog": 0}

    assert user.post(f"{ACTIVITIES}/{read['id']}/complete").status_code == 200
    assert today(user)["summary"]["routines"] == {"total": 2, "completed": 1}


def test_midnight_rolls_tomorrow_into_today(user: TestClient, clock: Clock) -> None:
    task(user, "Book flights", schedule="tomorrow")
    done = task(user, "Finished yesterday", schedule="today")
    user.post(f"{TASKS}/{done['id']}/complete")
    left = task(user, "Left open", schedule="today")

    clock.advance(days=1)
    body = today(user)
    assert body["date"] == "2027-01-05"
    # Yesterday's finished task drops off; the open one becomes backlog.
    titles = {t["title"]: t["is_backlog"] for t in body["tasks"]}
    assert titles == {"Book flights": False, "Left open": True}
    assert body["summary"]["tasks"]["backlog"] == 1
    assert left["id"] in {t["id"] for t in body["tasks"]}


def test_archived_tasks_and_other_users_are_excluded(user: TestClient, make_client: Any) -> None:
    gone = task(user, "Archived", schedule="today")
    user.post(f"{TASKS}/{gone['id']}/archive")

    other = make_client()
    register(other, email="other@example.com")
    task(other, "Not mine", schedule="today")
    routine = create_routine(other)
    create_activity(other, routine["id"], "Their habit")

    body = today(user)
    assert body["tasks"] == [] and body["routines"] == [] and body["active_routines"] == []


def test_tasks_keep_manual_order(user: TestClient) -> None:
    a = task(user, "A", schedule="today")
    b = task(user, "B", schedule="today")
    c = task(user, "C", schedule="today")
    user.put(f"{TASKS}/order", json={"ids": [c["id"], a["id"], b["id"]]})
    assert [t["title"] for t in today(user)["tasks"]] == ["C", "A", "B"]


def test_routine_with_nothing_due_today_is_still_listed(user: TestClient) -> None:
    routine = create_routine(user)
    create_activity(user, routine["id"], "Swim", {"type": "weekdays", "weekdays": [2]})
    body = today(user)
    assert body["routines"] == []
    assert [r["name"] for r in body["active_routines"]] == [routine["name"]]
