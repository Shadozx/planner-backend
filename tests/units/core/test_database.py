import pytest
from sqlalchemy import (
    CheckConstraint,
    Column,
    ForeignKey,
    Integer,
    MetaData,
    String,
    Table,
    UniqueConstraint,
)
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import InvalidRequestError
from sqlalchemy.schema import CreateIndex, CreateTable

from app.core.database import NAMING_CONVENTION, Base

POSTGRES = postgresql.dialect()
PRIORITY_CHECK = "priority >= 0"

PRIMARY_KEY_NAME = "pk_tasks"
FOREIGN_KEY_NAME = "fk_tasks_user_id_users"
UNIQUE_NAME = "uq_tasks_user_id_title"
CHECK_NAME = "ck_tasks_priority_non_negative"
INDEX_NAME = "ix_tasks_title"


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
