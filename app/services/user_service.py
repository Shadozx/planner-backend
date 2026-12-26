import structlog
from sessionwarden import EmailAlreadyRegistered, PasswordInvalidCharacters

from app.core.auth import AppAuthService
from app.core.exceptions import AlreadyExistsException, ValidationException
from app.core.unit_of_work import UnitOfWork
from app.models import User
from app.repositories.user_repository import UserRepository
from app.schemas.user import UserCreate, UserResponse

logger = structlog.get_logger()

EMAIL_EXISTS_MESSAGE = "User with this email already exists"
USERNAME_EXISTS_MESSAGE = "User with this username already exists"
PASSWORD_INVALID_CHARACTERS_MESSAGE = "Password contains characters that are not allowed"


class UserService:
    def __init__(
        self,
        user_repository: UserRepository,
        unit_of_work: UnitOfWork,
        *,
        auth_service: AppAuthService,
    ) -> None:
        self.user_repository = user_repository
        self.unit_of_work = unit_of_work
        self.auth_service = auth_service

    async def register_user(self, user: UserCreate) -> UserResponse:
        try:
            await self.auth_service.ensure_email_available(user.email)
        except EmailAlreadyRegistered as err:
            raise AlreadyExistsException(EMAIL_EXISTS_MESSAGE, loc=("email",)) from err

        if await self.user_repository.get_by_username(user.username):
            raise AlreadyExistsException(USERNAME_EXISTS_MESSAGE, loc=("username",))

        # Release the read transaction's connection before waiting for Argon2
        await self.unit_of_work.commit()

        try:
            hashed_password = await self.auth_service.hash_new_password(user.password)
        except PasswordInvalidCharacters as err:
            raise ValidationException(
                PASSWORD_INVALID_CHARACTERS_MESSAGE, loc=("password",)
            ) from err

        created_user = await self.user_repository.add(
            User(username=user.username, email=user.email, hashed_password=hashed_password)
        )
        await self.unit_of_work.commit()

        # Without str the log would hold the repr, UUID('...'), rather than the value itself
        logger.info("user_register_success", user_id=str(created_user.id))

        return UserResponse.model_validate(created_user)
