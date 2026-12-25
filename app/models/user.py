from datetime import datetime

from sessionwarden.sqlalchemy import UserAuthMixin
from sqlalchemy import DateTime, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.clock import utc_now
from app.core.database import Base
from app.models.mixins import UUIDPrimaryKeyMixin

MAX_USERNAME_LENGTH = 50


# UserAuthMixin adds email, hashed_password, password_changed_at and password_version
class User(UUIDPrimaryKeyMixin, UserAuthMixin, Base):
    __tablename__ = "users"

    username: Mapped[str] = mapped_column(String(MAX_USERNAME_LENGTH))

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    # A username is unique regardless of case. A lookup by username must filter by the same
    # lower(username) expression, or PostgreSQL cannot use this index.
    __table_args__ = (Index("uq_users_username_lower", text("lower(username)"), unique=True),)
