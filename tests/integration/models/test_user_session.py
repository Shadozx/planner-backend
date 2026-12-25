import uuid
from datetime import datetime, timedelta

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import utc_now
from app.models import User, UserSession

REFRESH_TOKEN_HASH = "0" * 64
SESSION_LIFETIME = timedelta(days=30)

# The name sessionwarden gives its check: the naming convention must not rewrite it
REVOKED_REASON_CHECK_NAME = "check_user_session_revoked_reason_matches_revoked_at"


def make_user_session(user_id: uuid.UUID, *, revoked_at: datetime | None = None) -> UserSession:
    return UserSession(
        user_id=user_id,
        refresh_token_hash=REFRESH_TOKEN_HASH,
        expires_at=utc_now() + SESSION_LIFETIME,
        revoked_at=revoked_at,
    )


async def session_count(db_session: AsyncSession) -> int | None:
    return await db_session.scalar(select(func.count()).select_from(UserSession))


class TestUserSession:
    async def test_user_session_user_deleted_cascades(
        self, db_session: AsyncSession, user: User
    ) -> None:
        db_session.add(make_user_session(user.id))
        await db_session.flush()
        assert await session_count(db_session) == 1

        await db_session.delete(user)
        await db_session.flush()

        assert await session_count(db_session) == 0

    async def test_user_session_revoked_at_without_revoked_reason_raises_integrity_error(
        self, db_session: AsyncSession, user: User
    ) -> None:
        db_session.add(make_user_session(user.id, revoked_at=utc_now()))

        with pytest.raises(IntegrityError, match=REVOKED_REASON_CHECK_NAME):
            await db_session.flush()
