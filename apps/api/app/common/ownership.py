import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import Base
from app.core.exceptions import NotFoundError


def get_owned_or_404[M: Base](
    db: Session,
    model: type[M],
    resource_id: uuid.UUID,
    user_id: uuid.UUID,
    *,
    for_update: bool = False,
) -> M:
    """Load a user-owned row (a model with `id` and `user_id` columns) or raise 404.

    Another user's row is reported as *not found* rather than *forbidden*, so ids can't
    be probed. `for_update=True` locks the row for the rest of the transaction.
    """
    columns = model.__table__.c
    stmt = select(model).where(columns.id == resource_id, columns.user_id == user_id)
    if for_update:
        stmt = stmt.with_for_update()
    row = db.scalar(stmt)
    if row is None:
        raise NotFoundError()
    return row
