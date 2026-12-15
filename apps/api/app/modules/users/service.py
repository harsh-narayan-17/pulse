from sqlalchemy.orm import Session

from app.modules.users.models import User
from app.modules.users.schemas import ProfileUpdateIn


def update_profile(db: Session, user: User, data: ProfileUpdateIn) -> User:
    """Update name and/or timezone.

    Changing the timezone only affects how *future* dates are evaluated; stored UTC
    timestamps and recorded local completion dates are never rewritten.
    """
    if data.name is not None:
        user.name = data.name
    if data.timezone is not None:
        user.timezone = data.timezone
    db.commit()
    db.refresh(user)
    return user
