from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext
from sqlalchemy import Engine

from app.core.database import Base
from tests.conftest import alembic_config


def test_models_match_migrations(engine: Engine) -> None:
    """Fails if a model changed without a corresponding Alembic migration."""
    with engine.connect() as connection:
        context = MigrationContext.configure(connection, opts={"compare_type": True})
        diff = compare_metadata(context, Base.metadata)
    assert diff == []


def test_migrations_downgrade_and_upgrade_cleanly(engine: Engine) -> None:
    config = alembic_config()
    command.downgrade(config, "base")
    command.upgrade(config, "head")
