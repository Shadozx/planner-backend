import uuid

import pytest
from sessionwarden import (
    AuthService,
    AuthServiceBusy,
    EmailAlreadyRegistered,
    PasswordInvalidCharacters,
)
from structlog.testing import capture_logs

from app.core.clock import utc_now
from app.core.error_codes import ErrorCode
from app.core.exceptions import AlreadyExistsException, FieldError, ValidationException
from app.core.unit_of_work import UnitOfWork
from app.models import User
from app.repositories.user_repository import UserRepository
from app.schemas.user import UserCreate, UserResponse
from app.services.user_service import (
    EMAIL_EXISTS_MESSAGE,
    PASSWORD_INVALID_CHARACTERS_MESSAGE,
    USERNAME_EXISTS_MESSAGE,
    UserService,
)

EMAIL = "new.user@example.com"
USERNAME = "NewUser"
PASSWORD = "correct horse battery staple"
HASHED_PASSWORD = "not-a-real-hash"
PENDING_HASH_COUNT = 22

# One before hashing, one after the user is added
COMMIT_COUNT = 2


def as_persisted(user: User) -> User:
    """The user as it comes back from add(): flush applies the column defaults."""

    user.id = uuid.uuid7()
    user.created_at = utc_now()
    return user


class TestRegisterUser:
    @pytest.fixture
    def data(self) -> UserCreate:
        return UserCreate(username=USERNAME, email=EMAIL, password=PASSWORD)

    @pytest.fixture(autouse=True)
    def free_username_and_email(
        self, auth_service_mock: AuthService, user_repo_mock: UserRepository
    ) -> None:
        user_repo_mock.get_by_username.return_value = None
        user_repo_mock.add.side_effect = as_persisted
        auth_service_mock.hash_new_password.return_value = HASHED_PASSWORD

    async def test_register_user_returns_created_user(
        self,
        user_service: UserService,
        auth_service_mock: AuthService,
        user_repo_mock: UserRepository,
        unit_of_work_mock: UnitOfWork,
        data: UserCreate,
    ) -> None:
        result = await user_service.register_user(data)

        created_user = user_repo_mock.add.call_args.args[0]
        assert result == UserResponse.model_validate(created_user)
        assert created_user.username == data.username
        assert created_user.email == data.email
        assert created_user.hashed_password == HASHED_PASSWORD
        auth_service_mock.ensure_email_available.assert_awaited_once_with(data.email)
        auth_service_mock.hash_new_password.assert_awaited_once_with(data.password)
        assert unit_of_work_mock.commit.await_count == COMMIT_COUNT

    async def test_register_user_commits_before_hashing_password(
        self,
        user_service: UserService,
        auth_service_mock: AuthService,
        user_repo_mock: UserRepository,
        unit_of_work_mock: UnitOfWork,
        data: UserCreate,
    ) -> None:
        async def hash_password(password: str) -> str:
            auth_service_mock.ensure_email_available.assert_awaited_once_with(data.email)
            user_repo_mock.get_by_username.assert_awaited_once_with(data.username)
            unit_of_work_mock.commit.assert_awaited_once_with()
            user_repo_mock.add.assert_not_awaited()
            return HASHED_PASSWORD

        auth_service_mock.hash_new_password.side_effect = hash_password

        await user_service.register_user(data)

        auth_service_mock.hash_new_password.assert_awaited_once_with(data.password)

    async def test_register_user_logs_only_user_id(
        self, user_service: UserService, data: UserCreate
    ) -> None:
        with capture_logs() as logs:
            result = await user_service.register_user(data)

        assert logs == [
            {"event": "user_register_success", "log_level": "info", "user_id": str(result.id)}
        ]

    async def test_register_user_existing_email_raises_already_exists(
        self,
        user_service: UserService,
        auth_service_mock: AuthService,
        user_repo_mock: UserRepository,
        data: UserCreate,
    ) -> None:
        auth_service_mock.ensure_email_available.side_effect = EmailAlreadyRegistered()

        with pytest.raises(AlreadyExistsException) as exc_info:
            await user_service.register_user(data)

        assert exc_info.value.errors == [
            FieldError(("email",), ErrorCode.ALREADY_EXISTS, EMAIL_EXISTS_MESSAGE)
        ]
        auth_service_mock.hash_new_password.assert_not_awaited()
        user_repo_mock.add.assert_not_awaited()

    async def test_register_user_existing_username_raises_already_exists(
        self,
        user_service: UserService,
        auth_service_mock: AuthService,
        user_repo_mock: UserRepository,
        data: UserCreate,
    ) -> None:
        user_repo_mock.get_by_username.return_value = User(username=data.username)

        with pytest.raises(AlreadyExistsException) as exc_info:
            await user_service.register_user(data)

        assert exc_info.value.errors == [
            FieldError(("username",), ErrorCode.ALREADY_EXISTS, USERNAME_EXISTS_MESSAGE)
        ]
        auth_service_mock.hash_new_password.assert_not_awaited()
        user_repo_mock.add.assert_not_awaited()

    async def test_register_user_password_invalid_characters_raises_validation_exception(
        self,
        user_service: UserService,
        auth_service_mock: AuthService,
        user_repo_mock: UserRepository,
        data: UserCreate,
    ) -> None:
        auth_service_mock.hash_new_password.side_effect = PasswordInvalidCharacters()

        with pytest.raises(ValidationException) as exc_info:
            await user_service.register_user(data)

        assert exc_info.value.errors == [
            FieldError(
                ("password",), ErrorCode.VALIDATION_FAILED, PASSWORD_INVALID_CHARACTERS_MESSAGE
            )
        ]
        user_repo_mock.add.assert_not_awaited()

    async def test_register_user_full_hash_queue_raises_auth_service_busy(
        self,
        user_service: UserService,
        auth_service_mock: AuthService,
        user_repo_mock: UserRepository,
        data: UserCreate,
    ) -> None:
        # Passes through the service: the exception handler turns it into a 503
        auth_service_mock.hash_new_password.side_effect = AuthServiceBusy(PENDING_HASH_COUNT)

        with pytest.raises(AuthServiceBusy):
            await user_service.register_user(data)

        user_repo_mock.add.assert_not_awaited()
