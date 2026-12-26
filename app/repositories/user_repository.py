from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_username(self, username: str) -> User | None:
        # The expression of the uq_users_username_lower index, so PostgreSQL can use it
        return await self.session.scalar(
            select(User).where(func.lower(User.username) == username.lower())
        )

    async def add(self, user: User) -> User:
        self.session.add(user)
        # The id and created_at defaults are applied on flush
        await self.session.flush()

        return user
