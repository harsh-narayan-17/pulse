"""Statistics API: plan gating, and every number checked against seeded history.

The clock is Monday 4 Jan 2027, 12:00 in Kolkata. Seeded history:
- Read (daily), 27 Dec - 3 Jan: done every day except 30 Dec; today still open.
- Gym (3 times a week): week of 21 Dec met (21, 23, 25), week of 28 Dec missed
  (29 Dec and 2 Jan only); this week open.
"""

import uuid
from datetime import date, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.modules.routine_activities.models import RoutineActivity
from app.modules.routine_execution.models import OccurrenceStatus
from tests.auth.helpers import error_code, register
from tests.clock import Clock
from tests.factories import make_completion, make_occurrence
from tests.routines.helpers import create_activity, create_routine

STATS = "/api/v1/statistics"
PLAN = "/api/v1/users/me/plan"


@pytest.fixture
def user(client: TestClient, clock: Clock) -> TestClient:
    register(client)
    return client


@pytest.fixture
def premium(user: TestClient) -> TestClient:
    response = user.put(PLAN, json={"plan": "premium"})
    assert response.status_code == 200, response.text
    return user


def seed_day(db: Session, activity_id: str, day: date, done: bool) -> None:
    activity = db.get(RoutineActivity, uuid.UUID(activity_id))
    assert activity is not None
    occurrence = make_occurrence(
        db, activity, day, status=OccurrenceStatus.COMPLETED if done else OccurrenceStatus.MISSED
    )
    if done:
        make_completion(db, occurrence)


def seed_week(db: Session, activity_id: str, monday: date, dates: list[date]) -> None:
    activity = db.get(RoutineActivity, uuid.UUID(activity_id))
    assert activity is not None
    occurrence = make_occurrence(
        db,
        activity,
        monday,
        period_end=monday + timedelta(days=6),
        scheduled_date=None,
        target_count=3,
        status=OccurrenceStatus.COMPLETED if len(dates) >= 3 else OccurrenceStatus.MISSED,
    )
    for day in dates:
        make_completion(db, occurrence, day)


@pytest.fixture
def history(premium: TestClient, db: Session) -> dict[str, Any]:
    routine = create_routine(premium)
    read = create_activity(premium, routine["id"], "Read")
    gym = create_activity(
        premium, routine["id"], "Gym", {"type": "times_per_week", "target_count": 3}
    )
    for n in range(27, 32):
        seed_day(db, read["id"], date(2026, 12, n), done=n != 30)
    for n in range(1, 4):
        seed_day(db, read["id"], date(2027, 1, n), done=True)
    seed_week(db, gym["id"], date(2026, 12, 21), [date(2026, 12, n) for n in (21, 23, 25)])
    seed_week(db, gym["id"], date(2026, 12, 28), [date(2026, 12, 29), date(2027, 1, 2)])
    db.flush()
    task = premium.post("/api/v1/tasks", json={"title": "Pay rent", "schedule": "today"}).json()
    premium.post(f"/api/v1/tasks/{task['id']}/complete")
    return {"routine": routine, "read": read, "gym": gym}


def stats(client: TestClient, **params: str) -> dict[str, Any]:
    response = client.get(STATS, params=params)
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


# --- plans ---------------------------------------------------------------------------


def test_requires_sign_in(client: TestClient) -> None:
    assert client.get(STATS).status_code == 401
    assert client.get(f"{STATS}/summary").status_code == 401


def test_free_plan_gets_the_summary_but_not_history(user: TestClient) -> None:
    response = user.get(STATS)
    assert response.status_code == 403
    assert error_code(response) == "premium_required"
    assert response.json()["error"]["details"] == {"feature": "historical_analytics"}
    assert user.get(f"{STATS}/summary").status_code == 200


def test_plan_switch_changes_entitlements_both_ways(user: TestClient) -> None:
    body = user.put(PLAN, json={"plan": "premium"}).json()
    assert body["plan"] == "premium" and body["historical_analytics"] is True
    assert user.get(STATS).status_code == 200

    body = user.put(PLAN, json={"plan": "free"}).json()
    assert body["plan"] == "free" and body["historical_analytics"] is False
    assert user.get(STATS).status_code == 403
    # Switching again is fine (one current subscription at a time).
    assert user.put(PLAN, json={"plan": "premium"}).status_code == 200
    assert user.put(PLAN, json={"plan": "premium"}).status_code == 200


def test_downgrade_keeps_routines_but_blocks_new_ones(user: TestClient) -> None:
    user.put(PLAN, json={"plan": "premium"})
    create_routine(user, "One")
    create_routine(user, "Two")
    body = user.put(PLAN, json={"plan": "free"}).json()
    assert body["active_routines"] == 2 and body["can_create_routine"] is False
    response = user.post("/api/v1/routines", json={"name": "Three"})
    assert response.status_code == 403
    assert len(user.get("/api/v1/routines").json()["items"]) == 2


def test_plan_switch_is_unavailable_in_production(
    user: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "environment", "production")
    response = user.put(PLAN, json={"plan": "premium"})
    assert response.status_code == 404


def test_plan_switch_validates_the_plan(user: TestClient) -> None:
    assert user.put(PLAN, json={"plan": "gold"}).status_code == 422


# --- numbers -------------------------------------------------------------------------


def test_new_user_has_no_misleading_numbers(premium: TestClient) -> None:
    body = stats(premium)
    assert body["routine_completion"] == {"completed": 0, "expected": 0, "rate": None}
    assert body["previous_routine_completion"]["rate"] is None
    assert body["current_streak"] == {"length": 0, "start": None, "end": None}
    assert all(day["level"] is None for day in body["heatmap"])
    assert body["routines"] == []


def test_weekly_numbers(premium: TestClient, history: dict[str, Any]) -> None:
    body = stats(premium, range="week")
    assert body["window"] == {"start": "2026-12-29", "end": "2027-01-04"}
    assert body["previous_window"] == {"start": "2026-12-22", "end": "2026-12-28"}
    # Read: 5 of 7 (30 Dec missed, today open). Gym: last week's goal missed (1).
    assert body["routine_completion"] == {"completed": 5, "expected": 8, "rate": 0.625}
    # Previous 7 days: Read 27, 28 and Gym's week of 21 Dec (met on 25 Dec).
    assert body["previous_routine_completion"] == {"completed": 3, "expected": 3, "rate": 1.0}
    assert body["tasks_completed"] == 1 and body["previous_tasks_completed"] == 0
    # 31 Dec - 3 Jan; today is still open, so it doesn't break the run.
    assert body["current_streak"] == {"length": 4, "start": "2026-12-31", "end": "2027-01-03"}
    assert body["longest_streak"]["length"] == 4

    trend = body["trend"]
    assert trend[0]["window"]["start"] == "2026-12-29" and len(trend) == 7
    assert trend[1]["routine_completion"]["rate"] == 0  # 30 Dec
    assert trend[5]["routine_completion"] == {"completed": 1, "expected": 2, "rate": 0.5}  # 3 Jan
    assert trend[6]["partial"] is True and trend[6]["tasks_completed"] == 1
    assert not any(p["partial"] for p in trend[:6])


def test_heatmap(premium: TestClient, history: dict[str, Any]) -> None:
    heat = {d["date"]: d["level"] for d in stats(premium)["heatmap"]}
    assert len(heat) == 31 and min(heat) == "2027-01-01"
    assert heat["2027-01-01"] == 4
    assert heat["2027-01-03"] == 2  # Read done, Gym's week missed
    assert heat["2027-01-04"] == 0  # today, nothing done yet
    assert heat["2027-01-05"] is None  # future


def test_monthly_range(premium: TestClient, history: dict[str, Any]) -> None:
    body = stats(premium, range="month")
    assert body["window"] == {"start": "2026-12-08", "end": "2027-01-04"}
    assert [p["window"] for p in body["trend"]] == [
        {"start": "2026-12-08", "end": "2026-12-14"},
        {"start": "2026-12-15", "end": "2026-12-21"},
        {"start": "2026-12-22", "end": "2026-12-28"},
        {"start": "2026-12-29", "end": "2027-01-04"},
    ]
    assert body["trend"][3]["routine_completion"]["rate"] == 0.625
    assert body["trend"][3]["partial"] is True
    assert body["routine_completion"] == {"completed": 8, "expected": 11, "rate": 8 / 11}


def test_activity_statistics(premium: TestClient, history: dict[str, Any]) -> None:
    (routine,) = stats(premium)["routines"]
    assert routine["name"] == history["routine"]["name"]
    assert routine["completion"]["rate"] == 0.625
    read, gym = routine["activities"]

    assert read["measure"] == "day"
    assert read["completion"] == {"completed": 5, "expected": 7, "rate": 5 / 7}
    assert [h["state"] for h in read["history"]] == [
        "done",
        "missed",
        "done",
        "done",
        "done",
        "done",
        "pending",
    ]
    assert read["current_streak"]["length"] == 4 and read["longest_streak"]["length"] == 4

    assert gym["measure"] == "period"
    assert gym["history"] == []
    assert gym["recent_periods"] == {"completed": 1, "expected": 2, "rate": 0.5}
    assert (gym["current_completed"], gym["current_target"]) == (0, 3)
    assert gym["current_streak"]["length"] == 0 and gym["longest_streak"]["length"] == 1


def test_archived_activities_stay_in_reports_while_they_have_history(
    premium: TestClient, db: Session, history: dict[str, Any]
) -> None:
    old = create_activity(premium, history["routine"]["id"], "Journal")
    seed_day(db, old["id"], date(2027, 1, 2), done=True)
    unused = create_activity(premium, history["routine"]["id"], "Unused")
    db.flush()
    premium.post(f"/api/v1/activities/{old['id']}/archive")
    premium.post(f"/api/v1/activities/{unused['id']}/archive")

    activities = stats(premium)["routines"][0]["activities"]
    names = {a["name"]: a["archived"] for a in activities}
    assert names == {"Read": False, "Gym": False, "Journal": True}
    # Its completion still counts in the routine's history.
    assert stats(premium)["routine_completion"]["completed"] == 6


def test_free_summary_is_this_week_so_far(user: TestClient) -> None:
    routine = create_routine(user)
    create_activity(user, routine["id"], "Read")
    read_today = user.get("/api/v1/today").json()["routines"][0]["items"][0]["activity"]["id"]
    user.post(f"/api/v1/activities/{read_today}/complete")
    task = user.post("/api/v1/tasks", json={"title": "x", "schedule": "today"}).json()
    user.post(f"/api/v1/tasks/{task['id']}/complete")

    body = user.get(f"{STATS}/summary").json()
    assert body["window"] == {"start": "2027-01-04", "end": "2027-01-04"}
    assert body["routine_completion"] == {"completed": 1, "expected": 1, "rate": 1.0}
    assert body["tasks_completed"] == 1


def test_users_only_see_their_own_history(history: dict[str, Any], make_client: Any) -> None:
    other = make_client()
    register(other, email="other@example.com")
    other.put(PLAN, json={"plan": "premium"})
    body = stats(other)
    assert body["routines"] == [] and body["routine_completion"]["expected"] == 0
    assert body["tasks_completed"] == 0
