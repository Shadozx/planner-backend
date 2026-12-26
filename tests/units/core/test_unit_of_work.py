import pytest
from pytest_mock import MockerFixture
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.unit_of_work import UnitOfWork


@pytest.fixture
def session_mock(mocker: MockerFixture) -> AsyncSession:
    return mocker.AsyncMock(spec=AsyncSession)


class TestCommit:
    async def test_commit_commits_session(self, session_mock: AsyncSession) -> None:
        await UnitOfWork(session_mock).commit()

        session_mock.commit.assert_awaited_once_with()
        session_mock.rollback.assert_not_awaited()


class TestRollback:
    async def test_rollback_rolls_session_back(self, session_mock: AsyncSession) -> None:
        await UnitOfWork(session_mock).rollback()

        session_mock.rollback.assert_awaited_once_with()
        session_mock.commit.assert_not_awaited()
