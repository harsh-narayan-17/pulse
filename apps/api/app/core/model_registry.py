"""Imports every ORM model so `Base.metadata` is complete.

Import this module (not individual models) wherever the full schema is needed:
Alembic's env.py, the application factory, and tests.
"""

from app.core.rate_limit import RateLimitHit
from app.modules.auth.models import RefreshToken, UserToken
from app.modules.routine_activities.models import RoutineActivity
from app.modules.routine_execution.models import RoutineCompletion, RoutineOccurrence
from app.modules.routines.models import Routine
from app.modules.subscriptions.models import Subscription
from app.modules.tasks.models import Task, TaskEvent
from app.modules.users.models import User

__all__ = [
    "RateLimitHit",
    "RefreshToken",
    "Routine",
    "RoutineActivity",
    "RoutineCompletion",
    "RoutineOccurrence",
    "Subscription",
    "Task",
    "TaskEvent",
    "User",
    "UserToken",
]
