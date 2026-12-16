"""Validated recurrence configuration (PRD §5.4).

The API takes and returns `{"type": ..., <config fields>}`; the database stores
`recurrence_type` plus the remaining fields as `recurrence_config` JSONB.

Conventions (documented in docs/data-model.md):
- Weekdays are ISO numbers: 1 = Monday … 7 = Sunday. Weeks run Monday to Sunday.
- `weekly` means once per calendar week, on any day; `monthly` once per calendar
  month, on any day. The interval is fixed at 1 in V1.
- `custom` is reserved and rejected until the standard types are reliable (Phase 5).
"""

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, field_validator

from app.modules.routine_activities.models import RecurrenceType


class _Recurrence(BaseModel):
    model_config = ConfigDict(extra="forbid")

    def to_config(self) -> dict[str, Any]:
        return self.model_dump(exclude={"type"})


class DailyRecurrence(_Recurrence):
    type: Literal[RecurrenceType.DAILY] = RecurrenceType.DAILY


class WeekdaysRecurrence(_Recurrence):
    type: Literal[RecurrenceType.WEEKDAYS] = RecurrenceType.WEEKDAYS
    weekdays: Annotated[
        list[Annotated[int, Field(ge=1, le=7, strict=True)]], Field(min_length=1, max_length=7)
    ]

    @field_validator("weekdays")
    @classmethod
    def _unique_sorted(cls, value: list[int]) -> list[int]:
        if len(set(value)) != len(value):
            raise ValueError("weekdays must not repeat")
        return sorted(value)


class TimesPerWeekRecurrence(_Recurrence):
    type: Literal[RecurrenceType.TIMES_PER_WEEK] = RecurrenceType.TIMES_PER_WEEK
    target_count: Annotated[int, Field(ge=1, le=7, strict=True)]


class WeeklyRecurrence(_Recurrence):
    type: Literal[RecurrenceType.WEEKLY] = RecurrenceType.WEEKLY
    interval: Literal[1] = 1


class MonthlyRecurrence(_Recurrence):
    type: Literal[RecurrenceType.MONTHLY] = RecurrenceType.MONTHLY
    interval: Literal[1] = 1


Recurrence = Annotated[
    DailyRecurrence
    | WeekdaysRecurrence
    | TimesPerWeekRecurrence
    | WeeklyRecurrence
    | MonthlyRecurrence,
    Field(discriminator="type"),
]

_adapter: TypeAdapter[Recurrence] = TypeAdapter(Recurrence)


def recurrence_from_db(recurrence_type: str, config: dict[str, Any]) -> Recurrence:
    """Rebuild the API shape from stored columns."""
    return _adapter.validate_python({"type": recurrence_type, **config})
