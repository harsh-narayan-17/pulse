import uuid
from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, Field, model_validator

from app.common.schemas import APIInput, APIModel
from app.common.timezones import validate_timezone
from app.modules.users.models import User

Name = Annotated[str, Field(min_length=1, max_length=100)]
Timezone = Annotated[str, Field(max_length=64), AfterValidator(validate_timezone)]


class UserOut(APIModel):
    id: uuid.UUID
    name: str
    email: str
    timezone: str
    email_verified: bool
    created_at: datetime

    @classmethod
    def from_user(cls, user: User) -> "UserOut":
        return cls(
            id=user.id,
            name=user.name,
            email=user.email,
            timezone=user.timezone,
            email_verified=user.email_verified_at is not None,
            created_at=user.created_at,
        )


class ProfileUpdateIn(APIInput):
    name: Name | None = None
    timezone: Timezone | None = None

    @model_validator(mode="after")
    def at_least_one_field(self) -> "ProfileUpdateIn":
        if self.name is None and self.timezone is None:
            raise ValueError("Provide at least one field to update")
        return self
