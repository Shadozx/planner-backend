import uuid

from sessionwarden.sqlalchemy import UserSessionMixin, revoked_reason_check
from sqlalchemy import CheckConstraint, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.schema import conv

from app.core.database import Base


def _revoked_reason_check() -> CheckConstraint:
    check = revoked_reason_check()
    # conv() marks the name as final, so the naming convention adds no prefix to it: with the
    # prefix the name would pass 63 characters and PostgreSQL would get a cut, hash-suffixed one
    check.name = conv(str(check.name))
    return check


# UserSessionMixin adds the id (a UUIDv4 of the library's own), the refresh token hashes,
# the lifetimes and the revocation columns
class UserSession(UserSessionMixin, Base):
    __tablename__ = "user_sessions"
    # Replaces the __table_args__ of the mixin, so its check is listed again here
    __table_args__ = (_revoked_reason_check(),)

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
