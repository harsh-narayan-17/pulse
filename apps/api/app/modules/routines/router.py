import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.common.dependencies import DbSession
from app.common.pagination import Page, PageParamsDep, paginate
from app.common.schemas import ErrorResponse
from app.modules.auth.dependencies import CurrentUser
from app.modules.routine_activities import service as activity_service
from app.modules.routine_activities.schemas import ActivityCreateIn, ActivityOut
from app.modules.routines import service
from app.modules.routines.models import Routine
from app.modules.routines.schemas import OrderIn, RoutineCreateIn, RoutineOut, RoutineUpdateIn

router = APIRouter(
    prefix="/routines",
    tags=["routines"],
    responses={
        401: {"model": ErrorResponse, "description": "Not authenticated"},
        404: {"model": ErrorResponse, "description": "Routine not found"},
    },
)

IncludeArchived = Annotated[
    bool, Query(description="Include archived routines and archived activities.")
]


def _out(db: DbSession, routines: list[Routine], *, include_archived: bool) -> list[RoutineOut]:
    grouped = service.activities_by_routine(
        db, [r.id for r in routines], include_archived=include_archived
    )
    return [
        RoutineOut.from_model(r, [ActivityOut.from_model(a) for a in grouped[r.id]])
        for r in routines
    ]


@router.get("")
def list_routines(
    user: CurrentUser, db: DbSession, page: PageParamsDep, include_archived: IncludeArchived = False
) -> Page[RoutineOut]:
    """The user's routines in display order (archived last), each with its activities."""
    stmt = service.routines_query(user.id, include_archived=include_archived)
    routines, total = paginate(db, stmt, page)
    return Page.build(_out(db, routines, include_archived=include_archived), total, page)


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    responses={403: {"model": ErrorResponse, "description": "Plan limit reached"}},
)
def create_routine(body: RoutineCreateIn, user: CurrentUser, db: DbSession) -> RoutineOut:
    routine = service.create_routine(db, user.id, body)
    return RoutineOut.from_model(routine, [])


@router.put("/order")
def reorder_routines(body: OrderIn, user: CurrentUser, db: DbSession) -> list[RoutineOut]:
    """Set the order of all active routines; `ids` must list each exactly once."""
    return _out(db, service.reorder_routines(db, user.id, body.ids), include_archived=False)


@router.get("/{routine_id}")
def get_routine(
    routine_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    include_archived: IncludeArchived = False,
) -> RoutineOut:
    routine = service.get_routine(db, user.id, routine_id)
    return _out(db, [routine], include_archived=include_archived)[0]


@router.patch("/{routine_id}")
def update_routine(
    routine_id: uuid.UUID, body: RoutineUpdateIn, user: CurrentUser, db: DbSession
) -> RoutineOut:
    routine = service.update_routine(db, user.id, routine_id, body)
    return _out(db, [routine], include_archived=False)[0]


@router.post("/{routine_id}/archive")
def archive_routine(routine_id: uuid.UUID, user: CurrentUser, db: DbSession) -> RoutineOut:
    routine = service.archive_routine(db, user.id, routine_id)
    return _out(db, [routine], include_archived=False)[0]


@router.post(
    "/{routine_id}/restore",
    responses={403: {"model": ErrorResponse, "description": "Plan limit reached"}},
)
def restore_routine(routine_id: uuid.UUID, user: CurrentUser, db: DbSession) -> RoutineOut:
    routine = service.restore_routine(db, user.id, routine_id)
    return _out(db, [routine], include_archived=False)[0]


@router.delete(
    "/{routine_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={409: {"model": ErrorResponse, "description": "Has history; archive instead"}},
)
def delete_routine(routine_id: uuid.UUID, user: CurrentUser, db: DbSession) -> None:
    service.delete_routine(db, user.id, routine_id)


@router.get("/{routine_id}/activities")
def list_activities(
    routine_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    include_archived: IncludeArchived = False,
) -> list[ActivityOut]:
    activities = activity_service.list_activities(
        db, user.id, routine_id, include_archived=include_archived
    )
    return [ActivityOut.from_model(a) for a in activities]


@router.post(
    "/{routine_id}/activities",
    status_code=status.HTTP_201_CREATED,
    responses={409: {"model": ErrorResponse, "description": "Routine is archived"}},
)
def create_activity(
    routine_id: uuid.UUID, body: ActivityCreateIn, user: CurrentUser, db: DbSession
) -> ActivityOut:
    return ActivityOut.from_model(activity_service.create_activity(db, user.id, routine_id, body))


@router.put("/{routine_id}/activities/order")
def reorder_activities(
    routine_id: uuid.UUID, body: OrderIn, user: CurrentUser, db: DbSession
) -> list[ActivityOut]:
    activities = activity_service.reorder_activities(db, user.id, routine_id, body.ids)
    return [ActivityOut.from_model(a) for a in activities]
