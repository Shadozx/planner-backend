from alembic import command
from alembic.config import Config
from sqlalchemy import URL, Connection, NullPool, text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

HEAD_REVISION = "head"


async def recreate_database(server_url: URL, name: str) -> None:
    # CREATE DATABASE cannot run inside a transaction, hence AUTOCOMMIT
    admin_engine = create_async_engine(server_url, isolation_level="AUTOCOMMIT", poolclass=NullPool)

    async with admin_engine.connect() as connection:
        await connection.execute(text(f'DROP DATABASE IF EXISTS "{name}"'))
        await connection.execute(text(f'CREATE DATABASE "{name}"'))

    await admin_engine.dispose()


def _upgrade(connection: Connection, config: Config) -> None:
    config.attributes["connection"] = connection
    command.upgrade(config, HEAD_REVISION)


async def upgrade(engine: AsyncEngine, config: Config) -> None:
    async with engine.begin() as connection:
        await connection.run_sync(_upgrade, config)
