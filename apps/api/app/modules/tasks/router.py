import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from app.common.dependencies import DbSession
from app.common.pagination import Page, PageParamsDep
from app.common.schemas import ErrorResponse
from app.modules.auth.dependencies import CurrentUser
from app.modules.routines.schemas import OrderIn
from app.modules.tasks import service
from app.modules.tasks.models import TaskBucket, TaskPriority
from app.modules.tasks.schemas import (
    TaskCreateIn,
    TaskEventOut,
    TaskOut,
    TaskSort,
    TaskState,
    TaskUpdateIn,
)

router = APIRouter(
    prefix="/tasks",
    tags=["tasks"],
    responses={401: {"model": ErrorResponse, "description": "Not authenticated"}},
)

_NOT_FOUND: dict[int | str, dict[str, object]] = {
    404: {"model": ErrorResponse, "description": "Task not found"}
}
_ARCHIVED: dict[int | str, dict[str, object]] = _NOT_FOUND | {
    409: {"model": ErrorResponse, "description": "Task is archived"}
}


@router.get("")
def list_tasks(
    user: CurrentUser,
    db: DbSession,
    page: PageParamsDep,
    state: TaskState = TaskState.CURRENT,
    bucket: TaskBucket | None = None,
    backlog: bool | None = None,
    priority: TaskPriority | None = None,
    q: Annotated[str | None, Query(max_length=200, description="Search in titles")] = None,
    sort: TaskSort = TaskSort.MANUAL,
    archived: bool = False,
) -> Page[TaskOut]:
    """Tasks with their derived bucket and backlog flag. Filter by bucket (`today`,
    `tomorrow`, `someday`) and/or `backlog=true`; backlog is a flag, not a bucket."""
    query = service.TaskQuery(
        state=state,
        bucket=bucket,
        backlog=backlog,
        priority=priority,
        search=q.strip() if q else None,
        sort=sort,
        archived=archived,
    )
    tasks, total, clock = service.list_tasks(db, user.id, query, page)
    return Page.build([TaskOut.from_task(t, clock) for t in tasks], total, page)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_task(body: TaskCreateIn, user: CurrentUser, db: DbSession) -> TaskOut:
    task = service.create_task(db, user.id, body)
    return TaskOut.from_task(task, service.clock_for(db, user.id))


@router.put(
    "/order",
    responses={422: {"model": ErrorResponse, "description": "Unknown, archived or repeated ids"}},
)
def reorder_tasks(body: OrderIn, user: CurrentUser, db: DbSession) -> list[TaskOut]:
    tasks = service.reorder_tasks(db, user.id, body.ids)
    clock = service.clock_for(db, user.id)
    return [TaskOut.from_task(t, clock) for t in tasks]


@router.get("/{task_id}", responses=_NOT_FOUND)
def get_task(task_id: uuid.UUID, user: CurrentUser, db: DbSession) -> TaskOut:
    return TaskOut.from_task(service.get_task(db, user.id, task_id), service.clock_for(db, user.id))


@router.patch("/{task_id}", responses=_ARCHIVED)
def update_task(
    task_id: uuid.UUID, body: TaskUpdateIn, user: CurrentUser, db: DbSession
) -> TaskOut:
    """Edit fields or reschedule. A reschedule records the previous deadline."""
    task = service.update_task(db, user.id, task_id, body)
    return TaskOut.from_task(task, service.clock_for(db, user.id))


@router.post("/{task_id}/complete", responses=_ARCHIVED)
def complete_task(task_id: uuid.UUID, user: CurrentUser, db: DbSession) -> TaskOut:
    task = service.complete_task(db, user.id, task_id)
    return TaskOut.from_task(task, service.clock_for(db, user.id))


@router.post("/{task_id}/reopen", responses=_ARCHIVED)
def reopen_task(task_id: uuid.UUID, user: CurrentUser, db: DbSession) -> TaskOut:
    task = service.reopen_task(db, user.id, task_id)
    return TaskOut.from_task(task, service.clock_for(db, user.id))


@router.post("/{task_id}/archive", responses=_NOT_FOUND)
def archive_task(task_id: uuid.UUID, user: CurrentUser, db: DbSession) -> TaskOut:
    task = service.archive_task(db, user.id, task_id)
    return TaskOut.from_task(task, service.clock_for(db, user.id))


@router.post("/{task_id}/restore", responses=_NOT_FOUND)
def restore_task(task_id: uuid.UUID, user: CurrentUser, db: DbSession) -> TaskOut:
    task = service.restore_task(db, user.id, task_id)
    return TaskOut.from_task(task, service.clock_for(db, user.id))


@router.delete(
    "/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=_NOT_FOUND
    | {409: {"model": ErrorResponse, "description": "Task was completed; archive it"}},
)
def delete_task(task_id: uuid.UUID, user: CurrentUser, db: DbSession) -> Response:
    service.delete_task(db, user.id, task_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{task_id}/events", responses=_NOT_FOUND)
def list_task_events(task_id: uuid.UUID, user: CurrentUser, db: DbSession) -> list[TaskEventOut]:
    """The task's history, oldest first (created, rescheduled, completed, …)."""
    return [TaskEventOut.model_validate(e) for e in service.list_events(db, user.id, task_id)]
