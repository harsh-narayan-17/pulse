import uuid
from datetime import datetime
from typing import Annotated

from pydantic import Field, model_validator

from app.common.schemas import APIInput, APIModel
from app.modules.routine_activities.schemas import ActivityOut
from app.modules.routines.models import Routine

RoutineName = Annotated[str, Field(min_length=1, max_length=100)]
RoutineDescription = Annotated[str, Field(max_length=500)]


class RoutineCreateIn(APIInput):
    name: RoutineName
    description: RoutineDescription | None = None


class RoutineUpdateIn(APIInput):
    name: RoutineName | None = None
    description: RoutineDescription | None = None

    @model_validator(mode="after")
    def _not_empty(self) -> "RoutineUpdateIn":
        if not self.model_fields_set:
            raise ValueError("Provide at least one field to update.")
        if "name" in self.model_fields_set and self.name is None:
            raise ValueError("name cannot be null.")
        return self


class OrderIn(APIInput):
    """A complete new order: every id must be listed exactly once."""

    ids: Annotated[list[uuid.UUID], Field(min_length=1, max_length=500)]


class RoutineOut(APIModel):
    id: uuid.UUID
    name: str
    description: str | None
    sort_order: int
    archived_at: datetime | None
    created_at: datetime
    updated_at: datetime
    activities: list[ActivityOut]

    @classmethod
    def from_model(cls, routine: Routine, activities: list[ActivityOut]) -> "RoutineOut":
        return cls(
            id=routine.id,
            name=routine.name,
            description=routine.description,
            sort_order=routine.sort_order,
            archived_at=routine.archived_at,
            created_at=routine.created_at,
            updated_at=routine.updated_at,
            activities=activities,
        )
