from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import NullPool, make_url, text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine
from testcontainers.community.postgres import PostgresContainer

# Must match the image in docker-compose.yml, so tests run on the version the app runs on
POSTGRES_IMAGE = "postgres:18-alpine"
ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"
MIGRATIONS_DATABASE = "migrations_test"


@pytest.fixture(scope="session")
def postgres_container() -> Iterator[PostgresContainer]:
    with PostgresContainer(POSTGRES_IMAGE, driver="asyncpg") as postgres:
        yield postgres


@pytest.fixture
def alembic_config() -> Config:
    return Config(ALEMBIC_INI)


@pytest.fixture
async def migrations_engine(postgres_container: PostgresContainer) -> AsyncIterator[AsyncEngine]:
    # The database is recreated for every test, so no test sees what another one left behind.
    # NullPool: an asyncpg connection belongs to its event loop, and every test has its own loop
    container_url = make_url(postgres_container.get_connection_url())
    admin_engine = create_async_engine(
        container_url, isolation_level="AUTOCOMMIT", poolclass=NullPool
    )

    async with admin_engine.connect() as connection:
        await connection.execute(text(f'DROP DATABASE IF EXISTS "{MIGRATIONS_DATABASE}"'))
        await connection.execute(text(f'CREATE DATABASE "{MIGRATIONS_DATABASE}"'))

    await admin_engine.dispose()

    engine = create_async_engine(
        container_url.set(database=MIGRATIONS_DATABASE), poolclass=NullPool
    )
    yield engine
    await engine.dispose()
