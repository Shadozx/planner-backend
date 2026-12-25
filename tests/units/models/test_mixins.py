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


class TestUUIDPrimaryKeyMixin:
    def test_uuid_primary_key_mixin_id_mapped_as_uuid_primary_key(self) -> None:
        assert isinstance(ID_COLUMN.type, Uuid)
        assert ID_COLUMN.primary_key

    def test_uuid_primary_key_mixin_id_has_no_server_default(self) -> None:
        assert ID_COLUMN.server_default is None

    def test_uuid_primary_key_mixin_id_not_given_defaults_to_uuid7(self) -> None:
        assert generate_id().version == UUID_VERSION

    def test_uuid_primary_key_mixin_id_default_called_twice_returns_different_values(self) -> None:
        assert generate_id() != generate_id()

    def test_uuid_primary_key_mixin_id_given_accepted(self) -> None:
        client_id = uuid.uuid7()

        assert SampleModel(id=client_id).id == client_id
