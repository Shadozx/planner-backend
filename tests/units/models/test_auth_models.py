from sessionwarden.sqlalchemy import build_auth_service
from sqlalchemy import CheckConstraint
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import build_auth_config, create_password_hasher
from app.core.config import get_settings
from app.models import User, UserSession

# The name sessionwarden gives its check, and the one the migration creates it under
REVOKED_REASON_CHECK_NAME = "check_user_session_revoked_reason_matches_revoked_at"


class TestUserSession:
    def test_user_session_revoked_reason_check_keeps_library_name(self) -> None:
        # Alembic does not compare check constraints, so a name the naming convention rewrote
        # would differ from the migration unnoticed
        check_names = {
            constraint.name
            for constraint in UserSession.__table__.constraints
            if isinstance(constraint, CheckConstraint)
        }

        assert check_names == {REVOKED_REASON_CHECK_NAME}


class TestBuildAuthService:
    async def test_build_auth_service_user_and_user_session_accepted(self) -> None:
        settings = get_settings()
        password_hasher = create_password_hasher(settings)

        try:
            # No database is needed: the library inspects the mapped classes, not the tables
            async with AsyncSession(expire_on_commit=False) as session:
                # Raises ValueError naming the model and the field when a model does not fit:
                # no index on the owner column, a lost check constraint, a nullable owner
                build_auth_service(
                    session,
                    user_model=User,
                    session_model=UserSession,
                    config=build_auth_config(settings),
                    password_hasher=password_hasher,
                )
        finally:
            password_hasher.shutdown()
