from collections.abc import AsyncIterator

import pytest
from pytest_mock import MockerFixture
from sqlalchemy import (
    CheckConstraint,
    Column,
    Connection,
    ForeignKey,
    Integer,
    MetaData,
    String,
    Table,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import DBAPIError, InvalidRequestError
from sqlalchemy.ext.asyncio import AsyncEngine
from sqlalchemy.schema import CreateIndex, CreateTable

from app.core.config import get_settings
from app.core.database import NAMING_CONVENTION, Base, create_engine

POSTGRES = postgresql.dialect()
PRIORITY_CHECK = "priority >= 0"

PRIMARY_KEY_NAME = "pk_tasks"
FOREIGN_KEY_NAME = "fk_tasks_user_id_users"
UNIQUE_NAME = "uq_tasks_user_id_title"
CHECK_NAME = "ck_tasks_priority_non_negative"
INDEX_NAME = "ix_tasks_title"

EMAIL = "new.user@example.com"
DRIVER_ERROR_MESSAGE = "statement failed"


@pytest.fixture
def metadata() -> MetaData:
    # Separate from Base.metadata: a table registered there would need a migration
    metadata = MetaData(naming_convention=NAMING_CONVENTION)
    Table("users", metadata, Column("id", Integer, primary_key=True))
    return metadata


@pytest.fixture
def tasks(metadata: MetaData) -> Table:
    return Table(
        "tasks",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("user_id", ForeignKey("users.id")),
        Column("title", String, index=True),
        Column("priority", Integer),
        UniqueConstraint("user_id", "title"),
        CheckConstraint(PRIORITY_CHECK, name="priority_non_negative"),
    )


@pytest.fixture
def tasks_ddl(tasks: Table) -> str:
    return str(CreateTable(tasks).compile(dialect=POSTGRES))


class TestBase:
    def test_base_metadata_uses_naming_convention(self) -> None:
        assert Base.metadata.naming_convention == NAMING_CONVENTION


class TestNamingConvention:
    def test_naming_convention_primary_key_named_after_table(self, tasks_ddl: str) -> None:
        assert f"CONSTRAINT {PRIMARY_KEY_NAME} PRIMARY KEY" in tasks_ddl

    def test_naming_convention_foreign_key_named_after_column_and_referred_table(
        self, tasks_ddl: str
    ) -> None:
        assert f"CONSTRAINT {FOREIGN_KEY_NAME} FOREIGN KEY" in tasks_ddl

    def test_naming_convention_unique_constraint_named_after_every_column(
        self, tasks_ddl: str
    ) -> None:
        assert f"CONSTRAINT {UNIQUE_NAME} UNIQUE" in tasks_ddl

    def test_naming_convention_check_constraint_named_after_given_name(
        self, tasks_ddl: str
    ) -> None:
        assert f"CONSTRAINT {CHECK_NAME} CHECK" in tasks_ddl

    def test_naming_convention_index_named_after_column(self, tasks: Table) -> None:
        [index] = tasks.indexes

        index_ddl = str(CreateIndex(index).compile(dialect=POSTGRES))

        assert f"CREATE INDEX {INDEX_NAME} ON" in index_ddl

    def test_naming_convention_check_constraint_without_name_raises_invalid_request_error(
        self, metadata: MetaData
    ) -> None:
        with pytest.raises(InvalidRequestError, match="constraint is explicitly named"):
            Table("tasks", metadata, Column("priority", Integer), CheckConstraint(PRIORITY_CHECK))


class TestCreateEngine:
    @pytest.fixture
    async def engine(self) -> AsyncIterator[AsyncEngine]:
        engine = create_engine(get_settings())
        yield engine
        await engine.dispose()

    async def test_create_engine_failed_statement_hides_parameters(
        self, engine: AsyncEngine, mocker: MockerFixture
    ) -> None:
        # A stand-in for the driver's connection: the statement fails without a database, and
        # the text of the error is still built by SQLAlchemy from the settings of the engine
        driver_connection = mocker.Mock()
        # Otherwise the error counts as a lost connection, and the pool is invalidated
        driver_connection._connection.is_closed.return_value = False
        driver_connection.cursor.return_value.execute.side_effect = engine.dialect.dbapi.Error(
            DRIVER_ERROR_MESSAGE
        )
        connection = Connection(engine.sync_engine, connection=driver_connection)

        with pytest.raises(DBAPIError, match=DRIVER_ERROR_MESSAGE) as exc_info:
            connection.execute(text("SELECT :email"), {"email": EMAIL})

        assert EMAIL not in str(exc_info.value)
