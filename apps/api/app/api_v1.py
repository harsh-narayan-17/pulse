"""All versioned feature routes, mounted at /api/v1."""

from fastapi import APIRouter, Depends

from app.core.csrf import enforce_trusted_origin
from app.modules.auth.router import router as auth_router
from app.modules.routine_activities.router import router as activities_router
from app.modules.routine_execution.router import router as execution_router
from app.modules.routines.router import router as routines_router
from app.modules.statistics.router import router as statistics_router
from app.modules.subscriptions.router import router as subscriptions_router
from app.modules.tasks.router import router as tasks_router
from app.modules.today.router import router as today_router
from app.modules.users.router import router as users_router

API_PREFIX = "/api/v1"

api_router = APIRouter(prefix=API_PREFIX, dependencies=[Depends(enforce_trusted_origin)])
api_router.include_router(auth_router)
api_router.include_router(users_router)
api_router.include_router(subscriptions_router)
api_router.include_router(execution_router)  # before routines: /routines/agenda
api_router.include_router(routines_router)
api_router.include_router(activities_router)
api_router.include_router(tasks_router)
api_router.include_router(today_router)
api_router.include_router(statistics_router)
