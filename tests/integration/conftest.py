from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import pytest
import pytest_asyncio
from alembic.config import Config
from sqlalchemy import URL, NullPool, make_url
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from testcontainers.community.postgres import PostgresContainer

from app.models import User
from tests.integration.helpers import recreate_database, upgrade

# Must match the image in docker-compose.yml, so tests run on the version the app runs on
POSTGRES_IMAGE = "postgres:18-alpine"
ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"
MIGRATIONS_DATABASE = "migrations_test"
APP_DATABASE = "app_test"

USER_EMAIL = "owner@example.com"
USER_USERNAME = "owner"
# Never verified in these tests: a real Argon2 hash would only slow them down
USER_HASHED_PASSWORD = "not-a-real-hash"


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
    await recreate_database(container_url, MIGRATIONS_DATABASE)

    engine = create_async_engine(
        container_url.set(database=MIGRATIONS_DATABASE), poolclass=NullPool
    )
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def app_database_url(postgres_container: PostgresContainer) -> URL:
    # Built by the migrations, not by Base.metadata.create_all, so the tests run on the schema
    # the server gets. Migrated once for the whole run: db_session leaves no data behind.
    container_url = make_url(postgres_container.get_connection_url())
    await recreate_database(container_url, APP_DATABASE)

    url = container_url.set(database=APP_DATABASE)
    engine = create_async_engine(url, poolclass=NullPool)
    await upgrade(engine, Config(ALEMBIC_INI))
    await engine.dispose()

    return url


@pytest.fixture
async def db_session(app_database_url: URL) -> AsyncIterator[AsyncSession]:
    engine = create_async_engine(app_database_url, poolclass=NullPool)

    async with engine.connect() as connection:
        transaction = await connection.begin()
        # Commits and rollbacks of the code under test work on savepoints, so a rollback after
        # a failed call undoes only that call, and the outer transaction still discards
        # everything the test wrote
        async with AsyncSession(
            bind=connection, expire_on_commit=False, join_transaction_mode="create_savepoint"
        ) as session:
            yield session

        await transaction.rollback()

    await engine.dispose()


@pytest.fixture
async def user(db_session: AsyncSession) -> User:
    user = User(email=USER_EMAIL, username=USER_USERNAME, hashed_password=USER_HASHED_PASSWORD)
    db_session.add(user)
    await db_session.commit()

    return user
