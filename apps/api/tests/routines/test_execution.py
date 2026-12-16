"""Routine execution through the API: agenda, complete, reopen, missed periods,
timezones and schedule changes. The `clock` fixture moves time; the user is in
Asia/Kolkata unless a test changes it."""

from datetime import date, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.routine_execution.models import RoutineCompletion, RoutineOccurrence
from tests.auth.helpers import error_code, register
from tests.routines.conftest import Clock
from tests.routines.helpers import (
    ACTIVITIES,
    ROUTINES,
    create_activity,
    create_routine,
    make_premium,
    signed_in,
)

AGENDA = f"{ROUTINES}/agenda"
MON = date(2027, 1, 4)


def day(offset: int) -> date:
    """MON + offset days."""
    return MON + timedelta(days=offset)


def agenda(client: TestClient, on: date | None = None) -> dict[str, Any]:
    response = client.get(AGENDA, params={"date": on.isoformat()} if on else None)
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def items(body: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Agenda occurrences keyed by activity name."""
    return {
        item["activity"]["name"]: item["occurrence"]
        for routine in body["routines"]
        for item in routine["items"]
    }


def complete(client: TestClient, activity_id: str, on: date | None = None) -> Any:
    return client.post(
        f"{ACTIVITIES}/{activity_id}/complete", json={"date": on.isoformat()} if on else None
    )


def reopen(client: TestClient, activity_id: str, on: date | None = None) -> Any:
    return client.post(
        f"{ACTIVITIES}/{activity_id}/reopen", json={"date": on.isoformat()} if on else None
    )


def occurrences(db: Session, activity_id: str) -> list[tuple[date, date, str, int]]:
    rows = db.execute(
        select(
            RoutineOccurrence.period_start,
            RoutineOccurrence.period_end,
            RoutineOccurrence.status,
            RoutineOccurrence.target_count,
        )
        .where(RoutineOccurrence.activity_id == activity_id)
        .order_by(RoutineOccurrence.period_start, RoutineOccurrence.period_end)
    ).all()
    return [(s, e, str(st), t) for s, e, st, t in rows]


def completion_rows(db: Session, activity_id: str, *, live: bool | None = None) -> int:
    stmt = select(func.count()).where(RoutineCompletion.activity_id == activity_id)
    if live is not None:
        stmt = stmt.where(
            RoutineCompletion.undone_at.is_(None)
            if live
            else RoutineCompletion.undone_at.isnot(None)
        )
    return db.scalar(stmt) or 0


@pytest.fixture
def routine(client: TestClient, clock: Clock) -> dict[str, Any]:
    signed_in(client)
    return create_routine(client)


# --- daily ---------------------------------------------------------------------------


def test_daily_appears_every_day_and_each_day_is_separate(
    client: TestClient, clock: Clock, routine: dict[str, Any]
) -> None:
    read = create_activity(client, routine["id"], "Read")
    today = agenda(client)
    assert today["date"] == today["today"] == MON.isoformat()
    assert today["summary"] == {"total": 1, "completed": 0}
    assert items(today)["Read"]["status"] == "pending"

    done = complete(client, read["id"])
    assert done.status_code == 200
    assert done.json() | {"occurrence_id": None} == {
        "occurrence_id": None,
        "activity_id": read["id"],
        "date": MON.isoformat(),
        "period_start": MON.isoformat(),
        "period_end": MON.isoformat(),
        "scheduled_date": MON.isoformat(),
        "target_count": 1,
        "completed_count": 1,
        "completed_on_date": True,
        "completion_dates": [MON.isoformat()],
        "status": "completed",
    }
    assert agenda(client)["summary"] == {"total": 1, "completed": 1}

    # Completing today doesn't complete tomorrow.
    clock.advance(days=1)
    tomorrow = items(agenda(client))["Read"]
    assert (tomorrow["date"], tomorrow["status"], tomorrow["completed_count"]) == (
        day(1).isoformat(),
        "pending",
        0,
    )
    assert items(agenda(client, MON))["Read"]["status"] == "completed"


def test_completing_twice_is_idempotent(
    client: TestClient, db: Session, routine: dict[str, Any]
) -> None:
    read = create_activity(client, routine["id"], "Read")
    first, second = complete(client, read["id"]), complete(client, read["id"])
    assert first.status_code == second.status_code == 200
    assert second.json()["completed_count"] == 1
    assert completion_rows(db, read["id"]) == 1


def test_reopen_keeps_the_record(client: TestClient, db: Session, routine: dict[str, Any]) -> None:
    read = create_activity(client, routine["id"], "Read")
    complete(client, read["id"])
    reopened = reopen(client, read["id"])
    assert reopened.status_code == 200
    assert reopened.json()["status"] == "pending"
    assert reopened.json()["completed_on_date"] is False
    assert completion_rows(db, read["id"], live=False) == 1  # undone, not deleted

    assert complete(client, read["id"]).json()["status"] == "completed"
    assert completion_rows(db, read["id"]) == 2
    assert completion_rows(db, read["id"], live=True) == 1
    # Reopening something that isn't done is a no-op.
    reopen(client, read["id"])
    assert reopen(client, read["id"]).status_code == 200


def test_missed_days_are_recorded_not_carried_forward(
    client: TestClient, db: Session, clock: Clock, routine: dict[str, Any]
) -> None:
    read = create_activity(client, routine["id"], "Read")
    clock.advance(days=3)  # the user doesn't open Pulse Mon to Wed
    thursday = agenda(client)
    assert list(items(thursday)) == ["Read"]
    assert items(thursday)["Read"]["date"] == day(3).isoformat()
    assert occurrences(db, read["id"]) == [
        (day(0), day(0), "missed", 1),
        (day(1), day(1), "missed", 1),
        (day(2), day(2), "missed", 1),
        (day(3), day(3), "pending", 1),
    ]


def test_correcting_a_past_day(client: TestClient, clock: Clock, routine: dict[str, Any]) -> None:
    read = create_activity(client, routine["id"], "Read")
    clock.advance(days=1)
    agenda(client)  # Monday is now recorded as missed
    assert items(agenda(client, MON))["Read"]["status"] == "missed"

    fixed = complete(client, read["id"], MON)
    assert fixed.status_code == 200
    assert (fixed.json()["date"], fixed.json()["status"]) == (MON.isoformat(), "completed")
    assert items(agenda(client, MON))["Read"]["status"] == "completed"
    assert items(agenda(client))["Read"]["status"] == "pending"  # today unaffected

    assert reopen(client, read["id"], MON).json()["status"] == "missed"


def test_dates_outside_the_schedule_are_rejected(
    client: TestClient, clock: Clock, routine: dict[str, Any]
) -> None:
    read = create_activity(client, routine["id"], "Read")
    future = complete(client, read["id"], day(1))
    assert (future.status_code, error_code(future)) == (422, "date_in_future")
    before = complete(client, read["id"], day(-1))  # before the activity existed
    assert (before.status_code, error_code(before)) == (422, "not_scheduled")
    response = client.get(AGENDA, params={"date": day(1).isoformat()})
    assert (response.status_code, error_code(response)) == (422, "date_in_future")


# --- selected weekdays ---------------------------------------------------------------


def test_selected_weekdays(
    client: TestClient, db: Session, clock: Clock, routine: dict[str, Any]
) -> None:
    gym = create_activity(client, routine["id"], "Gym", {"type": "weekdays", "weekdays": [1, 3, 6]})
    assert "Gym" in items(agenda(client))  # Monday

    clock.advance(days=1)  # Tuesday
    assert "Gym" not in items(agenda(client))
    tuesday = complete(client, gym["id"])
    assert (tuesday.status_code, error_code(tuesday)) == (422, "not_scheduled")

    clock.advance(days=1)  # Wednesday
    done = complete(client, gym["id"])
    assert done.json()["scheduled_date"] == day(2).isoformat()
    # Monday was skipped: recorded as missed, not moved to Tuesday or Wednesday.
    assert occurrences(db, gym["id"]) == [
        (day(0), day(0), "missed", 1),
        (day(2), day(2), "completed", 1),
    ]


# --- N times per week ----------------------------------------------------------------


def test_three_times_per_week(
    client: TestClient, db: Session, clock: Clock, routine: dict[str, Any]
) -> None:
    gym = create_activity(
        client, routine["id"], "Gym", {"type": "times_per_week", "target_count": 3}
    )

    def progress() -> tuple[int, int, str]:
        o = items(agenda(client))["Gym"]
        return o["completed_count"], o["target_count"], o["status"]

    assert progress() == (0, 3, "pending")
    complete(client, gym["id"])
    complete(client, gym["id"])  # same day again: still one
    assert progress() == (1, 3, "pending")
    clock.advance(days=1)
    complete(client, gym["id"])
    assert progress() == (2, 3, "pending")
    clock.advance(days=2)  # Thursday
    assert complete(client, gym["id"]).json()["status"] == "completed"
    assert progress() == (3, 3, "completed")

    clock.advance(days=1)  # Friday: still visible as done for the week
    assert progress() == (3, 3, "completed")
    extra = complete(client, gym["id"])
    assert (extra.status_code, error_code(extra)) == (409, "target_reached")

    clock.advance(days=3)  # next Monday: the counter resets
    assert progress() == (0, 3, "pending")
    assert occurrences(db, gym["id"]) == [
        (day(0), day(6), "completed", 3),
        (day(7), day(13), "pending", 3),
    ]


def test_unmet_weekly_target_is_missed_and_first_week_is_prorated(
    client: TestClient, db: Session, clock: Clock, routine: dict[str, Any]
) -> None:
    clock.advance(days=5)  # created on a Saturday: 2 days left this week
    gym = create_activity(
        client, routine["id"], "Gym", {"type": "times_per_week", "target_count": 3}
    )
    assert items(agenda(client))["Gym"]["target_count"] == 2
    complete(client, gym["id"])
    clock.advance(days=2)  # Monday
    assert items(agenda(client))["Gym"]["target_count"] == 3
    assert occurrences(db, gym["id"])[0] == (day(0), day(6), "missed", 2)


# --- weekly and monthly --------------------------------------------------------------


def test_weekly_is_once_per_week_on_any_day(
    client: TestClient, clock: Clock, routine: dict[str, Any]
) -> None:
    clean = create_activity(client, routine["id"], "Clean room", {"type": "weekly"})
    clock.advance(days=1)
    assert complete(client, clean["id"]).json()["period_end"] == day(6).isoformat()
    clock.advance(days=2)
    assert items(agenda(client))["Clean room"]["status"] == "completed"
    again = complete(client, clean["id"])
    assert (again.status_code, error_code(again)) == (409, "target_reached")
    clock.advance(days=4)  # next Monday
    assert items(agenda(client))["Clean room"]["status"] == "pending"


def test_monthly_is_once_per_calendar_month(
    client: TestClient, clock: Clock, routine: dict[str, Any]
) -> None:
    finances = create_activity(client, routine["id"], "Review finances", {"type": "monthly"})
    clock.advance(days=6)  # Jan 10
    done = complete(client, finances["id"]).json()
    assert (done["period_start"], done["period_end"]) == ("2027-01-01", "2027-01-31")
    clock.advance(days=21)  # Jan 31
    assert items(agenda(client))["Review finances"]["status"] == "completed"
    clock.advance(days=1)  # Feb 1
    february = items(agenda(client))["Review finances"]
    assert (february["period_start"], february["period_end"], february["status"]) == (
        "2027-02-01",
        "2027-02-28",
        "pending",
    )


# --- timezones -----------------------------------------------------------------------


def test_the_day_rolls_over_at_local_midnight(
    client: TestClient, clock: Clock, routine: dict[str, Any]
) -> None:
    read = create_activity(client, routine["id"], "Read")
    clock.set_local("Asia/Kolkata", 2027, 1, 4, 23, 59)  # 18:29 UTC
    assert complete(client, read["id"]).json()["date"] == "2027-01-04"
    clock.advance(minutes=2)  # 00:01 in Kolkata, still the 4th in UTC
    today = agenda(client)
    assert today["today"] == "2027-01-05"
    assert items(today)["Read"]["status"] == "pending"


def test_user_behind_utc(client: TestClient, clock: Clock) -> None:
    register(client)
    client.patch("/api/v1/users/me", json={"timezone": "America/Los_Angeles"})
    routine = create_routine(client)
    create_activity(client, routine["id"], "Read")
    clock.set_local("America/Los_Angeles", 2027, 1, 4, 23, 30)  # Jan 5, 07:30 UTC
    assert agenda(client)["today"] == "2027-01-04"


def test_weeks_across_daylight_saving(client: TestClient, clock: Clock) -> None:
    register(client)
    client.patch("/api/v1/users/me", json={"timezone": "America/New_York"})
    clock.set_local("America/New_York", 2027, 3, 8, 9, 0)  # Monday before the change
    routine = create_routine(client)
    clean = create_activity(client, routine["id"], "Clean room", {"type": "weekly"})

    clock.set_local("America/New_York", 2027, 3, 14, 23, 30)  # Sunday after spring forward
    done = complete(client, clean["id"]).json()
    assert (done["date"], done["period_start"]) == ("2027-03-14", "2027-03-08")

    clock.advance(hours=1)  # 00:30 Monday local: a new week
    monday = items(agenda(client))["Clean room"]
    assert (monday["period_start"], monday["status"]) == ("2027-03-15", "pending")


def test_changing_timezone_moves_today_but_not_history(
    client: TestClient, db: Session, clock: Clock, routine: dict[str, Any]
) -> None:
    read = create_activity(client, routine["id"], "Read")
    complete(client, read["id"])
    client.patch("/api/v1/users/me", json={"timezone": "Pacific/Auckland"})
    clock.set_local("Pacific/Auckland", 2027, 1, 5, 9, 0)
    assert agenda(client)["today"] == "2027-01-05"
    assert (
        db.scalar(
            select(RoutineCompletion.completion_date).where(
                RoutineCompletion.activity_id == read["id"]
            )
        )
        == MON
    )


# --- schedule changes ----------------------------------------------------------------


def test_paused_days_are_neither_shown_nor_missed(
    client: TestClient, db: Session, clock: Clock, routine: dict[str, Any]
) -> None:
    read = create_activity(client, routine["id"], "Read")
    agenda(client)
    client.patch(f"{ACTIVITIES}/{read['id']}", json={"is_active": False})
    assert items(agenda(client)) == {}
    paused = complete(client, read["id"])
    assert (paused.status_code, error_code(paused)) == (409, "activity_paused")

    clock.advance(days=3)
    client.patch(f"{ACTIVITIES}/{read['id']}", json={"is_active": True})
    assert "Read" in items(agenda(client))
    # Monday (paused before anything was done) and Tue/Wed (paused) are not expected.
    assert occurrences(db, read["id"]) == [(day(3), day(3), "pending", 1)]


def test_pausing_keeps_what_was_already_done(
    client: TestClient, db: Session, clock: Clock, routine: dict[str, Any]
) -> None:
    read = create_activity(client, routine["id"], "Read")
    complete(client, read["id"])
    client.patch(f"{ACTIVITIES}/{read['id']}", json={"is_active": False})
    clock.advance(days=2)
    agenda(client)
    assert occurrences(db, read["id"]) == [(day(0), day(0), "completed", 1)]


def test_archived_routines_and_activities_leave_today_but_keep_history(
    client: TestClient, clock: Clock, routine: dict[str, Any]
) -> None:
    read = create_activity(client, routine["id"], "Read")
    write = create_activity(client, routine["id"], "Write")
    complete(client, read["id"])
    client.post(f"{ACTIVITIES}/{write['id']}/archive")
    assert list(items(agenda(client))) == ["Read"]

    client.post(f"{ROUTINES}/{routine['id']}/archive")
    assert agenda(client)["routines"] == []
    blocked = complete(client, read["id"])
    assert (blocked.status_code, error_code(blocked)) == (409, "activity_archived")

    clock.advance(days=1)
    # The past still shows what was done, even though it's archived now.
    assert items(agenda(client, MON))["Read"]["status"] == "completed"
    client.post(f"{ROUTINES}/{routine['id']}/restore")
    assert items(agenda(client))["Read"]["date"] == day(1).isoformat()


def test_changing_recurrence_keeps_history(
    client: TestClient, db: Session, clock: Clock, routine: dict[str, Any]
) -> None:
    read = create_activity(client, routine["id"], "Read")
    complete(client, read["id"])
    clock.advance(days=1)
    complete(client, read["id"])
    clock.advance(days=1)  # Wednesday: switch to Fridays only
    client.patch(
        f"{ACTIVITIES}/{read['id']}", json={"recurrence": {"type": "weekdays", "weekdays": [5]}}
    )
    assert "Read" not in items(agenda(client))
    clock.advance(days=2)
    assert "Read" in items(agenda(client))
    assert occurrences(db, read["id"]) == [
        (day(0), day(0), "completed", 1),
        (day(1), day(1), "completed", 1),
        (day(4), day(4), "pending", 1),
    ]


def test_changing_the_weekly_target_mid_week(
    client: TestClient, clock: Clock, routine: dict[str, Any]
) -> None:
    gym = create_activity(
        client, routine["id"], "Gym", {"type": "times_per_week", "target_count": 3}
    )
    complete(client, gym["id"])
    clock.advance(days=1)
    complete(client, gym["id"])
    clock.advance(days=1)

    def set_target(n: int) -> dict[str, Any]:
        client.patch(
            f"{ACTIVITIES}/{gym['id']}",
            json={"recurrence": {"type": "times_per_week", "target_count": n}},
        )
        return items(agenda(client))["Gym"]

    raised = set_target(5)  # progress is kept: 2/5
    assert (raised["completed_count"], raised["target_count"], raised["status"]) == (
        2,
        5,
        "pending",
    )
    lowered = set_target(2)
    assert (lowered["completed_count"], lowered["target_count"], lowered["status"]) == (
        2,
        2,
        "completed",
    )


def test_new_target_without_progress_is_capped_to_days_left(
    client: TestClient, clock: Clock, routine: dict[str, Any]
) -> None:
    gym = create_activity(
        client, routine["id"], "Gym", {"type": "times_per_week", "target_count": 3}
    )
    clock.advance(days=5)  # Saturday, nothing done yet
    client.patch(
        f"{ACTIVITIES}/{gym['id']}",
        json={"recurrence": {"type": "times_per_week", "target_count": 7}},
    )
    assert items(agenda(client))["Gym"]["target_count"] == 2


def test_untracked_activity_can_still_be_deleted_after_being_scheduled(
    client: TestClient, clock: Clock, routine: dict[str, Any]
) -> None:
    read = create_activity(client, routine["id"], "Read")
    clock.advance(days=2)
    agenda(client)  # creates pending/missed periods, which aren't history
    assert client.delete(f"{ACTIVITIES}/{read['id']}").status_code == 204
    assert client.delete(f"{ROUTINES}/{routine['id']}").status_code == 204


# --- agenda shape and access -------------------------------------------------------


def test_agenda_groups_by_routine_in_order(client: TestClient, db: Session, clock: Clock) -> None:
    make_premium(db, signed_in(client))
    morning, evening = create_routine(client, "Morning"), create_routine(client, "Evening")
    create_activity(client, evening["id"], "Journal")
    create_activity(client, morning["id"], "Stretch")
    create_activity(client, morning["id"], "Water", {"type": "weekdays", "weekdays": [2]})
    create_activity(client, morning["id"], "Run")
    body = agenda(client)
    assert [(r["name"], [i["activity"]["name"] for i in r["items"]]) for r in body["routines"]] == [
        ("Morning", ["Stretch", "Run"]),
        ("Evening", ["Journal"]),
    ]
    assert (body["week_start"], body["week_end"]) == (MON.isoformat(), day(6).isoformat())
    assert body["summary"] == {"total": 3, "completed": 0}


def test_other_users_cannot_track_or_see_activities(
    client: TestClient, make_client: Any, clock: Clock, routine: dict[str, Any]
) -> None:
    read = create_activity(client, routine["id"], "Read")
    intruder = make_client()
    register(intruder, email="intruder@example.com")
    assert complete(intruder, read["id"]).status_code == 404
    assert reopen(intruder, read["id"]).status_code == 404
    assert agenda(intruder)["routines"] == []
    assert items(agenda(client))["Read"]["completed_count"] == 0


def test_execution_routes_require_authentication(client: TestClient) -> None:
    some_id = "00000000-0000-0000-0000-000000000000"
    assert client.get(AGENDA).status_code == 401
    assert client.post(f"{ACTIVITIES}/{some_id}/complete").status_code == 401
    assert client.post(f"{ACTIVITIES}/{some_id}/reopen").status_code == 401


def test_completion_body_is_validated(client: TestClient, routine: dict[str, Any]) -> None:
    read = create_activity(client, routine["id"], "Read")
    for body in ({"date": "not-a-date"}, {"date": "2027-01-04", "extra": 1}):
        response = client.post(f"{ACTIVITIES}/{read['id']}/complete", json=body)
        assert response.status_code == 422
