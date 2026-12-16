"""Task API: placement scenarios from the PRD, editing, history, completion, archive,
delete, ordering, filtering and ownership. The clock starts on Monday 4 Jan 2027,
12:00 in Kolkata (the test user's timezone)."""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.auth.helpers import error_code, register
from tests.clock import Clock

TASKS = "/api/v1/tasks"


@pytest.fixture
def user(client: TestClient, clock: Clock) -> TestClient:
    register(client)
    return client


def create(client: TestClient, title: str = "Buy stamps", **fields: Any) -> dict[str, Any]:
    response = client.post(TASKS, json={"title": title} | fields)
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def get(client: TestClient, task_id: str) -> dict[str, Any]:
    response = client.get(f"{TASKS}/{task_id}")
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def titles(client: TestClient, **params: Any) -> list[str]:
    response = client.get(TASKS, params=params)
    assert response.status_code == 200, response.text
    return [t["title"] for t in response.json()["items"]]


def events(client: TestClient, task_id: str) -> list[dict[str, Any]]:
    response = client.get(f"{TASKS}/{task_id}/events")
    assert response.status_code == 200, response.text
    body: list[dict[str, Any]] = response.json()
    return body


# --- PRD critical scenarios ----------------------------------------------------------


def test_new_task_defaults_to_someday(user: TestClient) -> None:
    task = create(user)
    assert {k: task[k] for k in ("bucket", "manual_bucket", "status", "priority", "due_date")} == {
        "bucket": "someday",
        "manual_bucket": "someday",
        "status": "pending",
        "priority": "normal",
        "due_date": None,
    }
    assert [e["event_type"] for e in events(user, task["id"])] == ["created"]


def test_undated_someday_stays_in_someday(user: TestClient, clock: Clock) -> None:
    task = create(user, bucket="someday")
    clock.advance(days=10)
    assert get(user, task["id"])["bucket"] == "someday"


def test_undated_tomorrow_stays_until_moved(user: TestClient, clock: Clock) -> None:
    task = create(user, bucket="tomorrow")
    clock.advance(days=3)
    assert (get(user, task["id"])["bucket"], get(user, task["id"])["is_backlog"]) == (
        "tomorrow",
        False,
    )


def test_due_tomorrow_moves_into_today_without_being_rewritten(
    user: TestClient, clock: Clock
) -> None:
    task = create(user, due_date="2027-01-05")
    assert task["bucket"] == "tomorrow"
    assert titles(user, bucket="tomorrow") == ["Buy stamps"]
    clock.advance(days=1)
    later = get(user, task["id"])
    assert (later["bucket"], later["due_date"]) == ("today", "2027-01-05")
    assert later["updated_at"] == task["updated_at"]  # nothing was moved at midnight


def test_due_today_appears_in_today(user: TestClient) -> None:
    create(user, "Call dentist", due_date="2027-01-04")
    assert titles(user, bucket="today") == ["Call dentist"]


def test_unfinished_past_task_becomes_backlog(user: TestClient, clock: Clock) -> None:
    task = create(user, "Submit tax documents", due_date="2027-01-04")
    create(user, "Later", due_date="2027-01-08")
    clock.advance(days=2)
    late = get(user, task["id"])
    assert (late["bucket"], late["is_backlog"], late["is_overdue"]) == ("today", True, True)
    assert titles(user, backlog=True) == ["Submit tax documents"]
    assert "Submit tax documents" in titles(user, bucket="today")  # a flag, not a 4th bucket


def test_completing_removes_from_pending_views(user: TestClient, clock: Clock) -> None:
    task = create(user, due_date="2027-01-04")
    done = user.post(f"{TASKS}/{task['id']}/complete").json()
    assert (done["status"], done["is_backlog"]) == ("completed", False)
    assert done["completed_at"] is not None
    assert titles(user, state="pending") == []
    assert titles(user, bucket="today") == ["Buy stamps"]  # shown as done for the rest of today
    clock.advance(days=1)
    assert titles(user, bucket="today") == []
    assert titles(user, state="completed") == ["Buy stamps"]


def test_rescheduling_keeps_the_original_date_in_history(user: TestClient, clock: Clock) -> None:
    task = create(user, due_date="2027-01-04")
    clock.advance(days=2)  # now backlog
    moved = user.patch(f"{TASKS}/{task['id']}", json={"due_date": "2027-01-07"}).json()
    assert (moved["bucket"], moved["is_backlog"], moved["due_date"]) == (
        "tomorrow",
        False,
        "2027-01-07",
    )
    reschedule = events(user, task["id"])[-1]
    assert reschedule["event_type"] == "rescheduled"
    assert reschedule["previous_value"] == {
        "due_date": "2027-01-04",
        "due_at": None,
        "bucket": None,
    }
    assert reschedule["new_value"] == {"due_date": "2027-01-07", "due_at": None, "bucket": None}


def test_backlog_can_be_moved_to_someday(user: TestClient, clock: Clock) -> None:
    task = create(user, due_date="2027-01-04")
    clock.advance(days=1)
    parked = user.patch(f"{TASKS}/{task['id']}", json={"bucket": "someday"}).json()
    assert (parked["bucket"], parked["due_date"], parked["is_backlog"]) == ("someday", None, False)


# --- deadlines -----------------------------------------------------------------------


def test_timed_task_is_stored_as_an_instant(user: TestClient, clock: Clock) -> None:
    task = create(user, "Standup", due_date="2027-01-04", due_time="09:30")
    assert task["due_at"].startswith("2027-01-04T04:00:00")  # 09:30 in Kolkata
    assert (task["due_date"], task["due_time"], task["bucket"]) == ("2027-01-04", "09:30", "today")
    assert (task["is_overdue"], task["is_backlog"]) == (True, False)  # it's noon already

    later = create(user, "Review", due_date="2027-01-04", due_time="17:00")
    assert later["is_overdue"] is False


def test_timed_task_in_another_timezone(client: TestClient, clock: Clock) -> None:
    register(client)
    client.patch("/api/v1/users/me", json={"timezone": "America/Los_Angeles"})
    task = create(client, due_date="2027-01-04", due_time="09:00")
    assert task["due_at"].startswith("2027-01-04T17:00:00")
    # It's 3 Jan 22:30 in Los Angeles, so 4 Jan is tomorrow there.
    assert task["bucket"] == "tomorrow"


def test_changing_timezone_rederives_buckets(user: TestClient) -> None:
    task = create(user, due_date="2027-01-04", due_time="23:00")  # 17:30 UTC
    assert task["bucket"] == "today"
    user.patch("/api/v1/users/me", json={"timezone": "America/Los_Angeles"})
    moved = get(user, task["id"])
    assert (moved["bucket"], moved["due_date"], moved["due_time"]) == (
        "tomorrow",
        "2027-01-04",
        "09:30",
    )


def test_dates_later_than_tomorrow_wait_in_someday(user: TestClient, clock: Clock) -> None:
    task = create(user, due_date="2027-01-08")
    assert (task["bucket"], task["due_date"]) == ("someday", "2027-01-08")
    clock.advance(days=3)
    assert get(user, task["id"])["bucket"] == "tomorrow"


@pytest.mark.parametrize(
    "body",
    [
        {"title": ""},
        {"title": "   "},
        {"title": "x" * 501},
        {"title": "A", "due_time": "09:00"},  # time without a date
        {"title": "A", "due_date": "2027-01-04", "bucket": "today"},  # two placements
        {"title": "A", "bucket": "later"},
        {"title": "A", "priority": "urgent"},
        {"title": "A", "due_date": "04/01/2027"},
        {"title": "A", "status": "completed"},  # not settable here
    ],
)
def test_create_validation(user: TestClient, body: dict[str, Any]) -> None:
    assert user.post(TASKS, json=body).status_code == 422


# --- editing and history -----------------------------------------------------------


def test_edits_are_recorded(user: TestClient) -> None:
    task = create(user, bucket="someday")
    user.patch(
        f"{TASKS}/{task['id']}", json={"title": "Buy stamps and envelopes", "priority": "high"}
    )
    user.patch(f"{TASKS}/{task['id']}", json={"bucket": "today"})
    user.patch(f"{TASKS}/{task['id']}", json={"due_date": "2027-01-05", "due_time": "10:00"})
    user.patch(
        f"{TASKS}/{task['id']}", json={"due_date": "2027-01-05", "due_time": "10:00"}
    )  # no-op
    history = events(user, task["id"])
    assert [e["event_type"] for e in history] == [
        "created",
        "updated",
        "bucket_changed",
        "rescheduled",
    ]
    assert history[1]["previous_value"] == {"title": "Buy stamps", "priority": "normal"}
    assert history[1]["new_value"] == {"title": "Buy stamps and envelopes", "priority": "high"}
    assert history[2]["new_value"]["bucket"] == "today"
    assert get(user, task["id"])["due_time"] == "10:00"


@pytest.mark.parametrize(
    "body",
    [{}, {"title": None}, {"priority": None}, {"due_time": "10:00"}, {"extra": 1}],
)
def test_update_validation(user: TestClient, body: dict[str, Any]) -> None:
    task = create(user)
    assert user.patch(f"{TASKS}/{task['id']}", json=body).status_code == 422


def test_complete_and_reopen(user: TestClient) -> None:
    task = create(user, due_date="2027-01-04")
    first = user.post(f"{TASKS}/{task['id']}/complete").json()
    second = user.post(f"{TASKS}/{task['id']}/complete").json()
    assert first["completed_at"] == second["completed_at"]  # idempotent
    reopened = user.post(f"{TASKS}/{task['id']}/reopen").json()
    assert (reopened["status"], reopened["completed_at"]) == ("pending", None)
    user.post(f"{TASKS}/{task['id']}/reopen")  # no-op
    assert [e["event_type"] for e in events(user, task["id"])] == [
        "created",
        "completed",
        "reopened",
    ]


# --- archive and delete --------------------------------------------------------------


def test_archive_and_restore(user: TestClient) -> None:
    task = create(user)
    user.post(f"{TASKS}/{task['id']}/archive")
    assert titles(user) == []
    assert titles(user, archived=True) == ["Buy stamps"]
    for action in ("complete", "reopen"):
        blocked = user.post(f"{TASKS}/{task['id']}/{action}")
        assert (blocked.status_code, error_code(blocked)) == (409, "task_archived")
    edit = user.patch(f"{TASKS}/{task['id']}", json={"title": "x"})
    assert (edit.status_code, error_code(edit)) == (409, "task_archived")
    assert user.post(f"{TASKS}/{task['id']}/restore").json()["archived_at"] is None
    assert titles(user) == ["Buy stamps"]


def test_delete_only_without_completion_history(user: TestClient) -> None:
    fresh = create(user, "Fresh")
    assert user.delete(f"{TASKS}/{fresh['id']}").status_code == 204
    assert user.get(f"{TASKS}/{fresh['id']}").status_code == 404

    done = create(user, "Done once")
    user.post(f"{TASKS}/{done['id']}/complete")
    user.post(f"{TASKS}/{done['id']}/reopen")
    refused = user.delete(f"{TASKS}/{done['id']}")
    assert (refused.status_code, error_code(refused)) == (409, "task_has_history")
    assert user.post(f"{TASKS}/{done['id']}/archive").status_code == 200


# --- ordering, sorting, filtering --------------------------------------------------


def test_reorder_a_list(user: TestClient) -> None:
    a, b, c = (create(user, t, due_date="2027-01-04")["id"] for t in ("A", "B", "C"))
    create(user, "Someday thing")
    response = user.put(f"{TASKS}/order", json={"ids": [c, a, b]})
    assert response.status_code == 200
    assert [t["title"] for t in response.json()] == ["C", "A", "B"]
    assert titles(user, bucket="today") == ["C", "A", "B"]
    assert titles(user, bucket="someday") == ["Someday thing"]


def test_reorder_rejects_bad_ids(user: TestClient, make_client: Any) -> None:
    a = create(user, "A")["id"]
    other = make_client()
    register(other, email="other@example.com")
    theirs = create(other, "Theirs")["id"]
    for ids in ([a, a], [a, theirs], ["00000000-0000-0000-0000-000000000000"]):
        response = user.put(f"{TASKS}/order", json={"ids": ids})
        assert (response.status_code, error_code(response)) == (422, "invalid_order")


def test_sorting_and_filtering(user: TestClient) -> None:
    create(user, "Low later", priority="low", due_date="2027-01-04", due_time="18:00")
    create(user, "High undated", priority="high", bucket="today")
    create(user, "Normal early", due_date="2027-01-04", due_time="08:00")
    create(user, "Normal all day", due_date="2027-01-04")
    today = {"bucket": "today"}
    assert titles(user, **today) == ["Low later", "High undated", "Normal early", "Normal all day"]
    assert titles(user, **today, sort="due") == [
        "Normal early",
        "Low later",
        "Normal all day",  # date-only counts as end of day
        "High undated",
    ]
    assert titles(user, **today, sort="priority") == [
        "High undated",
        "Normal early",
        "Normal all day",
        "Low later",
    ]
    assert titles(user, **today, sort="created")[0] == "Normal all day"
    assert titles(user, priority="high") == ["High undated"]
    assert titles(user, q="normal") == ["Normal early", "Normal all day"]
    assert titles(user, q="100%") == []  # wildcards are literal

    page = user.get(TASKS, params={"limit": 2, "offset": 1}).json()
    assert (page["total"], len(page["items"]), page["items"][0]["title"]) == (4, 2, "High undated")


# --- access --------------------------------------------------------------------------


def test_other_users_cannot_see_or_change_tasks(user: TestClient, make_client: Any) -> None:
    task = create(user)
    intruder = make_client()
    register(intruder, email="intruder@example.com")
    task_url = f"{TASKS}/{task['id']}"
    for method, url in [
        ("get", task_url),
        ("patch", task_url),
        ("delete", task_url),
        ("get", f"{task_url}/events"),
        ("post", f"{task_url}/complete"),
        ("post", f"{task_url}/reopen"),
        ("post", f"{task_url}/archive"),
        ("post", f"{task_url}/restore"),
    ]:
        kwargs = {"json": {"title": "Mine now"}} if method == "patch" else {}
        assert getattr(intruder, method)(url, **kwargs).status_code == 404, (method, url)
    assert intruder.get(TASKS).json()["items"] == []
    assert get(user, task["id"])["title"] == "Buy stamps"


def test_task_routes_require_authentication(client: TestClient) -> None:
    some_id = "00000000-0000-0000-0000-000000000000"
    assert client.get(TASKS).status_code == 401
    assert client.post(TASKS, json={"title": "A"}).status_code == 401
    assert client.patch(f"{TASKS}/{some_id}", json={"title": "A"}).status_code == 401
    assert client.post(f"{TASKS}/{some_id}/complete").status_code == 401
    assert client.put(f"{TASKS}/order", json={"ids": [some_id]}).status_code == 401


# --- schedule shortcut (resolved on the server, in the user's timezone) --------------


def test_schedule_shortcut_uses_the_users_today(user: TestClient, clock: Clock) -> None:
    clock.set_local("Asia/Kolkata", 2027, 1, 5, 0, 30)  # just after midnight in Kolkata
    today = create(user, "A", schedule="today", due_time="09:00")
    tomorrow = create(user, "B", schedule="tomorrow")
    someday = create(user, "C", schedule="someday")
    assert (today["due_date"], today["due_time"], today["bucket"]) == (
        "2027-01-05",
        "09:00",
        "today",
    )
    assert (tomorrow["due_date"], tomorrow["bucket"]) == ("2027-01-06", "tomorrow")
    assert (someday["due_date"], someday["manual_bucket"]) == (None, "someday")

    clock.advance(days=2)  # A is now backlog; move it to today
    moved = user.patch(f"{TASKS}/{today['id']}", json={"schedule": "today"}).json()
    assert (moved["due_date"], moved["is_backlog"], moved["due_time"]) == (
        "2027-01-07",
        False,
        None,
    )


@pytest.mark.parametrize(
    "body",
    [
        {"title": "A", "schedule": "today", "due_date": "2027-01-04"},
        {"title": "A", "schedule": "today", "bucket": "today"},
        {"title": "A", "schedule": "someday", "due_time": "09:00"},
        {"title": "A", "schedule": "next-week"},
    ],
)
def test_schedule_validation(user: TestClient, body: dict[str, Any]) -> None:
    assert user.post(TASKS, json=body).status_code == 422
