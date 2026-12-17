from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api_v1 import api_router
from app.common.schemas import ErrorResponse
from app.core import model_registry  # noqa: F401  (registers all ORM models)
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import REQUEST_ID_HEADER, RequestContextMiddleware
from app.core.monitoring import init_monitoring
from app.core.proxy import ProxyGuardMiddleware
from app.modules.health.router import router as health_router


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level, settings.log_format)
    init_monitoring(settings)

    production = settings.environment == "production"
    app = FastAPI(
        title="Pulse API",
        version="0.1.0",
        # The schema and docs are for development; production doesn't advertise them.
        openapi_url=None if production else "/openapi.json",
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
    # Runs after request context (so refusals carry a request id), before CORS.
    app.add_middleware(ProxyGuardMiddleware)
    app.add_middleware(RequestContextMiddleware)

    # Health checks live at the root so hosts, smoke tests and warm-up pings can probe them.
    app.include_router(health_router)
    app.include_router(api_router)

    return app


app = create_app()
