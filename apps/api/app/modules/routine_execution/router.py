"""Routine execution endpoints. Registered before the routines router so that
`/routines/agenda` isn't captured by `/routines/{routine_id}`."""

import datetime as dt
import uuid

from fastapi import APIRouter, Query

from app.common.dependencies import DbSession
from app.common.schemas import ErrorResponse
from app.modules.auth.dependencies import CurrentUser
from app.modules.routine_execution import service
from app.modules.routine_execution.schemas import AgendaOut, CompletionIn, OccurrenceOut

router = APIRouter(
    tags=["routine execution"],
    responses={401: {"model": ErrorResponse, "description": "Not authenticated"}},
)

_EXECUTION_ERRORS: dict[int | str, dict[str, object]] = {
    404: {"model": ErrorResponse, "description": "Activity not found"},
    409: {
        "model": ErrorResponse,
        "description": "Activity archived or paused, or the period's target is already reached",
    },
    422: {"model": ErrorResponse, "description": "Not scheduled on that date, or a future date"},
}


@router.get(
    "/routines/agenda",
    responses={422: {"model": ErrorResponse, "description": "Future date"}},
)
def get_agenda(
    user: CurrentUser,
    db: DbSession,
    date: dt.date | None = Query(default=None, description="Local date; defaults to today"),
) -> AgendaOut:
    """Activities expected on a date, grouped by routine, with each period's progress."""
    return AgendaOut.from_agenda(service.agenda(db, user.id, date))


@router.post("/activities/{activity_id}/complete", responses=_EXECUTION_ERRORS)
def complete_activity(
    activity_id: uuid.UUID, user: CurrentUser, db: DbSession, body: CompletionIn | None = None
) -> OccurrenceOut:
    """Complete an activity for today (or a past date, as a correction). Idempotent."""
    state = service.complete(db, user.id, activity_id, body.date if body else None)
    return OccurrenceOut.from_state(state)


@router.post("/activities/{activity_id}/reopen", responses=_EXECUTION_ERRORS)
def reopen_activity(
    activity_id: uuid.UUID, user: CurrentUser, db: DbSession, body: CompletionIn | None = None
) -> OccurrenceOut:
    """Undo the completion for today (or a past date). The record is kept, marked undone."""
    state = service.reopen(db, user.id, activity_id, body.date if body else None)
    return OccurrenceOut.from_state(state)
