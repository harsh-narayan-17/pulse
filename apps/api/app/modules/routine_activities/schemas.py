import uuid
from datetime import datetime
from typing import Annotated, Any

from pydantic import Field, model_validator

from app.common.schemas import APIInput, APIModel
from app.modules.recurrence.schemas import Recurrence, recurrence_from_db
from app.modules.routine_activities.models import RoutineActivity

ActivityName = Annotated[str, Field(min_length=1, max_length=200)]
Description = Annotated[str, Field(max_length=2000)]
# Lucide icon key, e.g. "book-open". The frontend owns the icon set.
Icon = Annotated[str, Field(max_length=50, pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")]


class ActivityCreateIn(APIInput):
    name: ActivityName
    description: Description | None = None
    icon: Icon | None = None
    recurrence: Recurrence
    is_active: bool = True


class ActivityUpdateIn(APIInput):
    name: ActivityName | None = None
    description: Description | None = None
    icon: Icon | None = None
    recurrence: Recurrence | None = None
    is_active: bool | None = None
    # Move the activity to another (non-archived) routine of the same user.
    routine_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def _not_empty(self) -> "ActivityUpdateIn":
        if not self.model_fields_set:
            raise ValueError("Provide at least one field to update.")
        for field in ("name", "recurrence", "is_active", "routine_id"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null.")
        return self


class ActivityOut(APIModel):
    id: uuid.UUID
    routine_id: uuid.UUID
    name: str
    description: str | None
    icon: str | None
    recurrence: Recurrence
    sort_order: int
    is_active: bool
    archived_at: datetime | None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_model(cls, activity: RoutineActivity) -> "ActivityOut":
        data: dict[str, Any] = {
            field: getattr(activity, field) for field in cls.model_fields if field != "recurrence"
        }
        data["recurrence"] = recurrence_from_db(
            activity.recurrence_type, activity.recurrence_config
        )
        return cls(**data)
