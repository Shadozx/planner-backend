import traceback
from collections.abc import AsyncIterator

import pytest
from pydantic import SecretStr
from sqlalchemy import URL
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.config import get_settings
from app.core.database import HIDDEN_ERROR_DETAIL, create_engine, create_session_factory
from app.models import User

EMAIL = "new.user@example.com"
USERNAME_SECOND_LINE = "second line"
# Postgres copies the line break into DETAIL as it is
USERNAME = f"first line\n{USERNAME_SECOND_LINE}"


class TestCreateEngine:
    @pytest.fixture
    async def engine(self, app_database_url: URL) -> AsyncIterator[AsyncEngine]:
        settings = get_settings().model_copy(
            update={
                "postgres_user": app_database_url.username,
                "postgres_password": SecretStr(app_database_url.password),
                "postgres_server": app_database_url.host,
                "postgres_port": app_database_url.port,
                "postgres_db": app_database_url.database,
            }
        )
        engine = create_engine(settings)
        yield engine
        await engine.dispose()

    async def test_create_engine_constraint_violation_hides_error_detail(
        self, engine: AsyncEngine
    ) -> None:
        # Never committed: the failed flush is rolled back when the session closes
        async with create_session_factory(engine)() as session:
            session.add(User(email=EMAIL, username=USERNAME, hashed_password=None))
            with pytest.raises(IntegrityError) as exc_info:
                await session.flush()

        # The whole chain, down to the driver's error, as it is written to the log
        error_text = "".join(traceback.format_exception(exc_info.value))
        assert EMAIL not in error_text
        assert USERNAME_SECOND_LINE not in error_text
        assert HIDDEN_ERROR_DETAIL in error_text
