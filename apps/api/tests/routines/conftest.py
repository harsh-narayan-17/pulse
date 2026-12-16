import uuid
from collections.abc import Iterator

import pytest
from sqlalchemy import Engine, delete
from sqlalchemy.orm import Session

from app.modules.users.models import User
from tests.factories import make_user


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
