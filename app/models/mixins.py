import uuid

from sqlalchemy.orm import Mapped, mapped_column


# Not for models whose id comes from a library: sessionwarden's UserSessionMixin declares its own
class UUIDPrimaryKeyMixin:
    # No server_default: the application generates the id, not the database
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid7)
