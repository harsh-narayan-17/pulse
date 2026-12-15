from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.common.schemas import ErrorResponse
from app.core import model_registry  # noqa: F401  (registers all ORM models)
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import REQUEST_ID_HEADER, RequestContextMiddleware
from app.modules.health.router import router as health_router

API_PREFIX = "/api/v1"


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level, settings.log_format)

    app = FastAPI(
        title="Pulse API",
        version="0.1.0",
        responses={
            422: {"model": ErrorResponse, "description": "Validation error"},
            500: {"model": ErrorResponse, "description": "Unexpected error"},
        },
    )

    register_exception_handlers(app)
    # Middleware order: the last one added runs first. Request context wraps everything,
    # so CORS responses and errors carry a request id and are logged.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=[REQUEST_ID_HEADER],
    )
    app.add_middleware(RequestContextMiddleware)

    # Health checks live at the root so Cloud Run / load balancers can probe them.
    app.include_router(health_router)
    # Feature routers are mounted under API_PREFIX from Phase 2 onwards.

    return app


app = create_app()
