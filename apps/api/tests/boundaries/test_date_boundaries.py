"""Date-boundary cases across tasks, routines and Today: daylight-saving changes,
the most extreme timezones, the exact due instant, the new year and leap years."""

from typing import Any

from fastapi.testclient import TestClient

from tests.auth.helpers import register
from tests.clock import Clock
from tests.routines.helpers import create_activity, create_routine

TASKS = "/api/v1/tasks"


def signed_up(client: TestClient, timezone: str, email: str = "claire@example.com") -> TestClient:
    register(client, email=email, timezone=timezone)
    return client


def task(client: TestClient, **fields: Any) -> dict[str, Any]:
    response = client.post(TASKS, json={"title": "t"} | fields)
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def today(client: TestClient) -> dict[str, Any]:
    body: dict[str, Any] = client.get("/api/v1/today").json()
    return body


# --- daylight saving -----------------------------------------------------------------


def test_deadline_in_the_skipped_spring_forward_hour(client: TestClient, clock: Clock) -> None:
    """02:30 doesn't exist in New York on 14 Mar 2027; it resolves to 03:30 that day."""
    clock.set_local("America/New_York", 2027, 3, 13, 12, 0)
    ny = signed_up(client, "America/New_York")
    t = task(ny, due_date="2027-03-14", due_time="02:30")
    assert (t["due_date"], t["due_time"], t["due_at"]) == (
        "2027-03-14",
        "03:30",
        "2027-03-14T07:30:00Z",
    )
    assert t["bucket"] == "tomorrow"


def test_deadline_in_the_repeated_fall_back_hour(client: TestClient, clock: Clock) -> None:
    """01:30 happens twice in New York on 7 Nov 2027; the first one (EDT) is used."""
    clock.set_local("America/New_York", 2027, 11, 7, 0, 30)
    ny = signed_up(client, "America/New_York")
    t = task(ny, due_date="2027-11-07", due_time="01:30")
    assert (t["due_time"], t["due_at"]) == ("01:30", "2027-11-07T05:30:00Z")
    clock.set_local("America/New_York", 2027, 11, 7, 1, 45)  # still the first 01:xx
    assert ny.get(f"{TASKS}/{t['id']}").json()["is_overdue"] is True


def test_routine_day_on_a_25_hour_day(client: TestClient, clock: Clock) -> None:
    clock.set_local("America/New_York", 2027, 11, 6, 12, 0)
    ny = signed_up(client, "America/New_York")
    routine = create_routine(ny)
    create_activity(ny, routine["id"], "Read")
    clock.set_local("America/New_York", 2027, 11, 7, 23, 30)  # late on the 25-hour day
    assert today(ny)["date"] == "2027-11-07"
    clock.advance(minutes=31)
    assert today(ny)["date"] == "2027-11-08"


# --- extreme timezones ---------------------------------------------------------------


def test_utc_plus_14_and_minus_11_see_different_days(
    client: TestClient, make_client: Any, clock: Clock
) -> None:
    clock.now = clock.now.replace(hour=10, minute=30)  # 4 Jan 10:30 UTC
    east = signed_up(client, "Pacific/Kiritimati")  # 5 Jan 00:30
    west = signed_up(make_client(), "Pacific/Pago_Pago", "west@example.com")  # 3 Jan 23:30
    assert today(east)["date"] == "2027-01-05"
    assert today(west)["date"] == "2027-01-03"
    # "Today" is resolved per user, never with the server's or UTC's date.
    assert task(east, schedule="today")["due_date"] == "2027-01-05"
    assert task(west, schedule="today")["due_date"] == "2027-01-03"
    assert task(west, schedule="tomorrow")["due_date"] == "2027-01-04"


# --- the exact due instant -----------------------------------------------------------


def test_overdue_starts_exactly_at_the_due_time(client: TestClient, clock: Clock) -> None:
    clock.set_local("Asia/Kolkata", 2027, 1, 4, 9, 0)
    user = signed_up(client, "Asia/Kolkata")
    t = task(user, schedule="today", due_time="17:00")
    clock.set_local("Asia/Kolkata", 2027, 1, 4, 16, 59, 59)
    assert user.get(f"{TASKS}/{t['id']}").json()["is_overdue"] is False
    clock.set_local("Asia/Kolkata", 2027, 1, 4, 17, 0, 0)
    fresh = user.get(f"{TASKS}/{t['id']}").json()
    assert fresh["is_overdue"] is True
    # Overdue today is not backlog: that starts at local midnight.
    assert (fresh["bucket"], fresh["is_backlog"]) == ("today", False)
    clock.set_local("Asia/Kolkata", 2027, 1, 5, 0, 0)
    assert user.get(f"{TASKS}/{t['id']}").json()["is_backlog"] is True


# --- new year and leap year ----------------------------------------------------------


def test_flexible_week_spans_the_new_year(client: TestClient, clock: Clock) -> None:
    clock.set_local("Asia/Kolkata", 2026, 12, 28, 9, 0)  # Monday
    user = signed_up(client, "Asia/Kolkata")
    routine = create_routine(user)
    gym = create_activity(user, routine["id"], "Gym", {"type": "times_per_week", "target_count": 2})
    user.post(f"/api/v1/activities/{gym['id']}/complete")
    clock.set_local("Asia/Kolkata", 2027, 1, 2, 9, 0)  # Saturday, same week
    occurrence = today(user)["routines"][0]["items"][0]["occurrence"]
    assert (occurrence["period_start"], occurrence["period_end"]) == ("2026-12-28", "2027-01-03")
    assert occurrence["completed_count"] == 1
    user.post(f"/api/v1/activities/{gym['id']}/complete")
    assert today(user)["summary"]["routines"] == {"total": 1, "completed": 1}


def test_monthly_activity_in_a_leap_february(client: TestClient, clock: Clock) -> None:
    clock.set_local("Asia/Kolkata", 2028, 2, 28, 9, 0)
    user = signed_up(client, "Asia/Kolkata")
    routine = create_routine(user)
    create_activity(user, routine["id"], "Budget", {"type": "monthly"})
    clock.set_local("Asia/Kolkata", 2028, 2, 29, 9, 0)
    occurrence = today(user)["routines"][0]["items"][0]["occurrence"]
    assert (occurrence["period_start"], occurrence["period_end"]) == ("2028-02-01", "2028-02-29")
    clock.set_local("Asia/Kolkata", 2028, 3, 1, 9, 0)
    occurrence = today(user)["routines"][0]["items"][0]["occurrence"]
    assert occurrence["period_start"] == "2028-03-01"
