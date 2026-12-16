"""Simultaneous requests on separate connections: task changes and plan switches stay
consistent (each locks its row, so they run one after the other)."""

import threading
import uuid
from collections.abc import Callable

from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from app.modules.subscriptions import service as subscriptions
from app.modules.subscriptions.models import CURRENT_STATUSES, Subscription, SubscriptionPlan
from app.modules.tasks import service as tasks
from app.modules.tasks.models import Task, TaskEvent, TaskEventType
from app.modules.tasks.schemas import TaskCreateIn, TaskSchedule
from tests.clock import Clock


def race(engine: Engine, actions: list[Callable[[Session], object]]) -> list[str]:
    barrier = threading.Barrier(len(actions))
    outcomes: list[str] = []

    def run(action: Callable[[Session], object]) -> None:
        with Session(engine) as session:
            barrier.wait()
            try:
                action(session)
                outcomes.append("ok")
            except Exception as exc:  # the outcome is what is asserted
                outcomes.append(type(exc).__name__)

    threads = [threading.Thread(target=run, args=(a,)) for a in actions]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=20)
    return outcomes


def test_simultaneous_task_completions_record_one_event(
    engine: Engine, committed_user: uuid.UUID, clock: Clock
) -> None:
    with Session(engine) as session:
        task = tasks.create_task(
            session, committed_user, TaskCreateIn(title="Pay rent", schedule=TaskSchedule.TODAY)
        )
        task_id = task.id
    outcomes = race(engine, [lambda s: tasks.complete_task(s, committed_user, task_id)] * 8)
    assert outcomes == ["ok"] * 8
    with Session(engine) as session:
        completed = session.scalar(
            select(func.count()).where(
                TaskEvent.task_id == task_id, TaskEvent.event_type == TaskEventType.COMPLETED
            )
        )
        assert completed == 1
        assert session.get(Task, task_id).status == "completed"  # type: ignore[union-attr]


def test_simultaneous_plan_switches_leave_one_current_subscription(
    engine: Engine, committed_user: uuid.UUID
) -> None:
    plans = [SubscriptionPlan.PREMIUM, SubscriptionPlan.FREE] * 4

    def switch(plan: SubscriptionPlan) -> Callable[[Session], object]:
        return lambda session: subscriptions.set_plan(session, committed_user, plan)

    outcomes = race(engine, [switch(p) for p in plans])
    assert outcomes == ["ok"] * len(plans)
    with Session(engine) as session:
        current = session.scalar(
            select(func.count()).where(
                Subscription.user_id == committed_user, Subscription.status.in_(CURRENT_STATUSES)
            )
        )
        assert current in (0, 1)
