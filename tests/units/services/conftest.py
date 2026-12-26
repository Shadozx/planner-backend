import pytest
from pytest_mock import MockerFixture
from sessionwarden import AuthService

from app.core.unit_of_work import UnitOfWork
from app.repositories.user_repository import UserRepository
from app.services.user_service import UserService


@pytest.fixture
def user_repo_mock(mocker: MockerFixture) -> UserRepository:
    return mocker.AsyncMock(spec=UserRepository)


@pytest.fixture
def unit_of_work_mock(mocker: MockerFixture) -> UnitOfWork:
    return mocker.AsyncMock(spec=UnitOfWork)


@pytest.fixture
def auth_service_mock(mocker: MockerFixture) -> AuthService:
    return mocker.AsyncMock(spec=AuthService)


@pytest.fixture
def user_service(
    user_repo_mock: UserRepository, unit_of_work_mock: UnitOfWork, auth_service_mock: AuthService
) -> UserService:
    return UserService(
        user_repository=user_repo_mock,
        unit_of_work=unit_of_work_mock,
        auth_service=auth_service_mock,
    )
