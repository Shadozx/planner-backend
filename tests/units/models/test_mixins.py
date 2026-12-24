import uuid

from sqlalchemy import Uuid
from sqlalchemy.orm import DeclarativeBase

from app.models.mixins import UUIDPrimaryKeyMixin

UUID_VERSION = 7


# Not app.core.database.Base: a model registered there would need a migration
class IsolatedBase(DeclarativeBase):
    pass


class SampleModel(UUIDPrimaryKeyMixin, IsolatedBase):
    __tablename__ = "samples"


ID_COLUMN = SampleModel.__table__.c.id


def generate_id() -> uuid.UUID:
    # SQLAlchemy calls the default on flush; calling it directly needs no database
    return ID_COLUMN.default.arg(None)


def test_id_is_uuid_primary_key() -> None:
    assert isinstance(ID_COLUMN.type, Uuid)
    assert ID_COLUMN.primary_key


def test_id_has_no_server_default() -> None:
    assert ID_COLUMN.server_default is None


def test_generated_id_is_uuid7() -> None:
    assert generate_id().version == UUID_VERSION


def test_generated_ids_are_unique() -> None:
    assert generate_id() != generate_id()


def test_id_passed_to_constructor_is_kept() -> None:
    client_id = uuid.uuid7()

    assert SampleModel(id=client_id).id == client_id
