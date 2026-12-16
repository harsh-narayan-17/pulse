import threading
import uuid
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, delete, update
from sqlalchemy.orm import Session

from app.modules.routines import service
from app.modules.routines.schemas import RoutineCreateIn
from app.modules.subscriptions.entitlements import PLAN_ENTITLEMENTS, PlanLimitError, current_plan
from app.modules.subscriptions.models import Subscription, SubscriptionPlan, SubscriptionStatus
from app.modules.users.models import User
from tests.factories import make_subscription, make_user
from tests.routines.helpers import ENTITLEMENTS, ROUTINES, create_routine, make_premium, signed_in


def test_free_entitlements(client: TestClient) -> None:
    signed_in(client)
    assert client.get(ENTITLEMENTS).json() == {
        "plan": "free",
        "max_active_routines": 1,
        "active_routines": 0,
        "can_create_routine": True,
        "multiple_routines": False,
        "routine_statistics": False,
        "historical_analytics": False,
    }
    create_routine(client)
    body = client.get(ENTITLEMENTS).json()
    assert body["active_routines"] == 1
    assert body["can_create_routine"] is False


def test_premium_entitlements(client: TestClient, db: Session) -> None:
    make_premium(db, signed_in(client))
    body = client.get(ENTITLEMENTS).json()
    assert body["plan"] == "premium"
    assert body["max_active_routines"] is None
    assert body["can_create_routine"] is True
    assert body["multiple_routines"] is True
    assert body["routine_statistics"] is True


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (SubscriptionStatus.ACTIVE, SubscriptionPlan.PREMIUM),
        (SubscriptionStatus.TRIALING, SubscriptionPlan.PREMIUM),
        (SubscriptionStatus.PAST_DUE, SubscriptionPlan.PREMIUM),
        (SubscriptionStatus.CANCELED, SubscriptionPlan.FREE),
        (SubscriptionStatus.EXPIRED, SubscriptionPlan.FREE),
    ],
)
def test_plan_follows_current_subscription(
    db: Session, status: SubscriptionStatus, expected: SubscriptionPlan
) -> None:
    user = make_user(db)
    make_subscription(db, user, status=status)
    assert current_plan(db, user.id) == expected


def test_every_plan_has_entitlements() -> None:
    assert set(PLAN_ENTITLEMENTS) == set(SubscriptionPlan)


def test_downgraded_user_keeps_routines_but_cannot_add(client: TestClient, db: Session) -> None:
    user_id = signed_in(client)
    make_premium(db, user_id)
    create_routine(client, "A")
    create_routine(client, "B")
    db.execute(
        update(Subscription)
        .where(Subscription.user_id == user_id)
        .values(status=SubscriptionStatus.CANCELED)
    )
    db.flush()

    assert client.get(ROUTINES).json()["total"] == 2
    response = client.post(ROUTINES, json={"name": "C"})
    assert response.status_code == 403


@pytest.fixture
def committed_user(engine: Engine) -> Iterator[uuid.UUID]:
    """A user committed outside the per-test transaction, for real concurrency."""
    with Session(engine) as session:
        user = make_user(session)
        session.commit()
        user_id = user.id
    yield user_id
    with Session(engine) as session:
        session.execute(delete(User).where(User.id == user_id))
        session.commit()


def test_concurrent_creates_cannot_exceed_free_limit(
    engine: Engine, committed_user: uuid.UUID
) -> None:
    """Two simultaneous "create routine" requests on Free: exactly one succeeds."""
    barrier = threading.Barrier(2)
    outcomes: list[str] = []

    def attempt(name: str) -> None:
        with Session(engine) as session:
            barrier.wait()
            try:
                service.create_routine(session, committed_user, RoutineCreateIn(name=name))
                outcomes.append("created")
            except PlanLimitError:
                outcomes.append("limited")

    threads = [threading.Thread(target=attempt, args=(n,)) for n in ("A", "B")]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=10)

    assert sorted(outcomes) == ["created", "limited"]
    with Session(engine) as session:
        assert service.active_routine_count(session, committed_user) == 1
