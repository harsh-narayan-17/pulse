import datetime as dt
import uuid

from app.common.schemas import APIInput, APIModel
from app.modules.recurrence.engine import week_bounds
from app.modules.routine_activities.schemas import ActivityOut
from app.modules.routine_execution.models import OccurrenceStatus
from app.modules.routine_execution.service import Agenda, OccurrenceState


class CompletionIn(APIInput):
    """Which local date to complete or reopen. Defaults to the user's today; a past
    date is a correction."""

    date: dt.date | None = None


class OccurrenceOut(APIModel):
    occurrence_id: uuid.UUID
    activity_id: uuid.UUID
    # The date this state was asked for (today, or the corrected day).
    date: dt.date
    period_start: dt.date
    period_end: dt.date
    scheduled_date: dt.date | None
    target_count: int
    completed_count: int
    completed_on_date: bool
    completion_dates: list[dt.date]
    status: OccurrenceStatus

    @classmethod
    def from_state(cls, state: OccurrenceState) -> "OccurrenceOut":
        o = state.occurrence
        return cls(
            occurrence_id=o.id,
            activity_id=o.activity_id,
            date=state.on_date,
            period_start=o.period_start,
            period_end=o.period_end,
            scheduled_date=o.scheduled_date,
            target_count=o.target_count,
            completed_count=state.completed_count,
            completed_on_date=state.completed_on_date,
            completion_dates=state.completion_dates,
            status=o.status,
        )


class AgendaItemOut(APIModel):
    activity: ActivityOut
    occurrence: OccurrenceOut


class AgendaRoutineOut(APIModel):
    id: uuid.UUID
    name: str
    description: str | None
    items: list[AgendaItemOut]


class AgendaSummary(APIModel):
    total: int
    completed: int


class AgendaOut(APIModel):
    date: dt.date
    today: dt.date
    week_start: dt.date
    week_end: dt.date
    routines: list[AgendaRoutineOut]
    summary: AgendaSummary

    @classmethod
    def from_agenda(cls, agenda: Agenda) -> "AgendaOut":
        week_start, week_end = week_bounds(agenda.day)
        routines = [
            AgendaRoutineOut(
                id=group.routine.id,
                name=group.routine.name,
                description=group.routine.description,
                items=[
                    AgendaItemOut(
                        activity=ActivityOut.from_model(item.activity),
                        occurrence=OccurrenceOut.from_state(item.state),
                    )
                    for item in group.items
                ],
            )
            for group in agenda.routines
        ]
        items = [item for group in routines for item in group.items]
        return cls(
            date=agenda.day,
            today=agenda.today,
            week_start=week_start,
            week_end=week_end,
            routines=routines,
            summary=AgendaSummary(
                total=len(items),
                completed=sum(i.occurrence.status == OccurrenceStatus.COMPLETED for i in items),
            ),
        )
