"""Alembic environment: URL from settings, multi-schema autogenerate."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

from forecast_to_floor.db.models import Base
from forecast_to_floor.settings import get_settings

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata
VERSION_TABLE_SCHEMA = "app"
# Tables in these schemas are written by loaders (pandas), not managed by migrations.
UNMANAGED_SCHEMAS = {"raw"}
# LangGraph's Postgres checkpointer creates and migrates its own tables in ``app``.
CHECKPOINT_PREFIX = "checkpoint"


def include_object(obj, name, type_, reflected, compare_to):  # type: ignore[no-untyped-def]
    schema = getattr(obj, "schema", None)
    table = obj.table if hasattr(obj, "table") else obj
    if schema is None and hasattr(obj, "table"):
        schema = obj.table.schema
    if schema == VERSION_TABLE_SCHEMA and str(table.name).startswith(CHECKPOINT_PREFIX):
        return False
    return schema not in UNMANAGED_SCHEMAS


def _url() -> str:
    return config.get_main_option("sqlalchemy.url") or get_settings().database_url


def run_migrations_offline() -> None:
    context.configure(
        url=_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        include_schemas=True,
        include_object=include_object,
        version_table_schema=VERSION_TABLE_SCHEMA,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(_url(), poolclass=pool.NullPool)
    with engine.connect() as connection:
        connection.exec_driver_sql(f"CREATE SCHEMA IF NOT EXISTS {VERSION_TABLE_SCHEMA}")
        connection.commit()
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            include_schemas=True,
            include_object=include_object,
            version_table_schema=VERSION_TABLE_SCHEMA,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
