import datetime as dt
import uuid
from collections.abc import Sequence

from app.common.schemas import APIModel
from app.modules.routine_execution.schemas import AgendaOut, AgendaRoutineOut, AgendaSummary
from app.modules.routine_execution.service import Agenda
from app.modules.routines.models import Routine
from app.modules.tasks.models import TaskStatus
from app.modules.tasks.schemas import TaskOut
from app.modules.tasks.service import DayTasks


class TaskSummary(APIModel):
    # Everything in Today's bucket: open, backlog and finished today.
    total: int
    completed: int
    # Open tasks from earlier days. They're part of `total`, not a fourth bucket.
    backlog: int


class TodaySummary(APIModel):
    routines: AgendaSummary
    tasks: TaskSummary


class TomorrowOut(APIModel):
    date: dt.date
    pending: int


class RoutineRef(APIModel):
    id: uuid.UUID
    name: str


class TodayOut(APIModel):
    """Everything the Today screen shows, in one response."""

    date: dt.date
    timezone: str
    week_start: dt.date
    week_end: dt.date
    routines: list[AgendaRoutineOut]
    # Every active routine, in display order, even those with nothing due today:
    # used for the empty state and quick-add.
    active_routines: list[RoutineRef]
    tasks: list[TaskOut]
    tomorrow: TomorrowOut
    summary: TodaySummary

    @classmethod
    def build(
        cls, agenda: Agenda, day_tasks: DayTasks, active_routines: Sequence[Routine]
    ) -> "TodayOut":
        routines = AgendaOut.from_agenda(agenda)
        clock = day_tasks.clock
        tasks = [TaskOut.from_task(t, clock) for t in day_tasks.today]
        return cls(
            date=routines.today,
            timezone=clock.timezone,
            week_start=routines.week_start,
            week_end=routines.week_end,
            routines=routines.routines,
            active_routines=[RoutineRef(id=r.id, name=r.name) for r in active_routines],
            tasks=tasks,
            tomorrow=TomorrowOut(date=clock.tomorrow, pending=day_tasks.tomorrow_pending),
            summary=TodaySummary(
                routines=routines.summary,
                tasks=TaskSummary(
                    total=len(tasks),
                    completed=sum(t.status == TaskStatus.COMPLETED for t in tasks),
                    backlog=sum(t.is_backlog for t in tasks),
                ),
            ),
        )
