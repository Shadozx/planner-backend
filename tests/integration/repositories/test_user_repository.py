import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User
from app.repositories.user_repository import UserRepository

EMAIL = "new.user@example.com"
USERNAME = "NewUser"
HASHED_PASSWORD = "not-a-real-hash"
UNKNOWN_USERNAME = "nobody"


@pytest.fixture
def user_repository(db_session: AsyncSession) -> UserRepository:
    return UserRepository(db_session)


class TestGetByUsername:
    async def test_get_by_username_returns_user(
        self, user_repository: UserRepository, user: User
    ) -> None:
        assert await user_repository.get_by_username(user.username) is user

    async def test_get_by_username_upper_case_argument_returns_user(
        self, user_repository: UserRepository, user: User
    ) -> None:
        assert await user_repository.get_by_username(user.username.upper()) is user

    async def test_get_by_username_mixed_case_stored_returns_user(
        self, user_repository: UserRepository
    ) -> None:
        mixed_case_user = await user_repository.add(
            User(email=EMAIL, username=USERNAME, hashed_password=HASHED_PASSWORD)
        )

        assert await user_repository.get_by_username(USERNAME.lower()) is mixed_case_user

    async def test_get_by_username_unknown_username_returns_none(
        self, user_repository: UserRepository, user: User
    ) -> None:
        assert await user_repository.get_by_username(UNKNOWN_USERNAME) is None


class TestAdd:
    async def test_add_persists_user(
        self, user_repository: UserRepository, db_session: AsyncSession
    ) -> None:
        created_user = await user_repository.add(
            User(email=EMAIL, username=USERNAME, hashed_password=HASHED_PASSWORD)
        )

        # Columns rather than the model, so the values come from the database, not the session
        row = (
            await db_session.execute(
                select(User.email, User.username, User.hashed_password).where(
                    User.id == created_user.id
                )
            )
        ).one()
        assert tuple(row) == (EMAIL, USERNAME, HASHED_PASSWORD)
        assert created_user.created_at is not None
