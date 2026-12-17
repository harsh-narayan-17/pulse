from collections.abc import Iterator

from sqlalchemy import MetaData, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings

# Deterministic constraint names so Alembic autogenerate and downgrades are stable.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_N_label)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_N_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


def connect_args(database_url: str) -> dict[str, object]:
    args: dict[str, object] = {
        "connect_timeout": 15,
        # Serverless hosts freeze idle instances; keepalives let a dead connection fail
        # fast instead of hanging the next request.
        "keepalives": 1,
        "keepalives_idle": 30,
        "keepalives_interval": 10,
        "keepalives_count": 3,
    }
    if "-pooler." in database_url:
        # Neon's pooler (PgBouncer, transaction mode) hands each transaction to any
        # server connection, so don't rely on server-side prepared statements.
        args["prepare_threshold"] = None
    return args


engine = create_engine(
    get_settings().database_url,
    # A serverless database (Neon) drops connections when it sleeps after 5 idle
    # minutes: check each connection before use, retire them before that, and give a
    # sleeping database a few seconds to wake.
    pool_pre_ping=True,
    pool_recycle=240,
    pool_size=5,
    max_overflow=5,
    connect_args=connect_args(get_settings().database_url),
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def get_db() -> Iterator[Session]:
    """FastAPI dependency yielding a request-scoped session.

    Services own their transaction boundaries (`with db.begin(): ...`); the session is
    always closed at the end of the request, rolling back anything left uncommitted.
    """
    with SessionLocal() as session:
        yield session
