from datetime import timedelta

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User

EMAIL = "new.user@example.com"
OTHER_EMAIL = "other.user@example.com"
USERNAME = "NewUser"
OTHER_USERNAME = "OtherUser"
HASHED_PASSWORD = "not-a-real-hash"

UUID_VERSION = 7
UTC_OFFSET = timedelta(0)

EMAIL_UNIQUE_NAME = "uq_users_email"
USERNAME_UNIQUE_NAME = "uq_users_username_lower"


def make_user(*, email: str = EMAIL, username: str = USERNAME) -> User:
    return User(email=email, username=username, hashed_password=HASHED_PASSWORD)


class TestUser:
    async def test_user_id_on_flush_defaults_to_uuid7(self, db_session: AsyncSession) -> None:
        user = make_user()
        db_session.add(user)

        # The default of the id column runs on flush, not in the constructor
        assert user.id is None

        await db_session.flush()

        assert user.id.version == UUID_VERSION

    async def test_user_created_at_on_flush_defaults_to_utc_time(
        self, db_session: AsyncSession
    ) -> None:
        user = make_user()
        db_session.add(user)

        await db_session.flush()

        assert user.created_at.utcoffset() == UTC_OFFSET

    async def test_user_email_duplicate_raises_integrity_error(
        self, db_session: AsyncSession
    ) -> None:
        db_session.add(make_user())
        await db_session.flush()

        db_session.add(make_user(username=OTHER_USERNAME))

        with pytest.raises(IntegrityError, match=EMAIL_UNIQUE_NAME):
            await db_session.flush()

    async def test_user_username_duplicate_in_other_case_raises_integrity_error(
        self, db_session: AsyncSession
    ) -> None:
        db_session.add(make_user())
        await db_session.flush()

        db_session.add(make_user(email=OTHER_EMAIL, username=USERNAME.upper()))

        with pytest.raises(IntegrityError, match=USERNAME_UNIQUE_NAME):
            await db_session.flush()
