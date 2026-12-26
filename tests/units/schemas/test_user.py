import uuid

import pytest
from pydantic import ValidationError
from sessionwarden import MAX_PASSWORD_LENGTH

from app.core.auth import MIN_PASSWORD_LENGTH
from app.core.clock import utc_now
from app.core.error_codes import FieldErrorCode
from app.models import User
from app.models.user import MAX_USERNAME_LENGTH
from app.schemas.user import UserCreate, UserResponse
from app.schemas.validators import MIN_USERNAME_LENGTH

USERNAME = "NewUser"
EMAIL = "new.user@example.com"
NON_ASCII_EMAIL = "us\u00e9r@example.com"
PASSWORD = "correct horse battery staple"
NO_BREAK_SPACE = "\u00a0"
HASHED_PASSWORD = "not-a-real-hash"

# The type Pydantic itself gives an address that EmailStr turns down
EMAIL_SYNTAX_ERROR_CODE = "value_error"


def make_user_create(
    *, username: str = USERNAME, email: str = EMAIL, password: str = PASSWORD
) -> UserCreate:
    return UserCreate(username=username, email=email, password=password)


def assert_single_error(error: ValidationError, field: str, code: str) -> None:
    assert [(item["loc"], item["type"]) for item in error.errors()] == [((field,), code)]


class TestUserCreate:
    def test_user_create_username_surrounding_spaces_stripped(self) -> None:
        assert make_user_create(username=f" {USERNAME} ").username == USERNAME

    def test_user_create_username_too_short_raises_validation_error(self) -> None:
        with pytest.raises(ValidationError) as exc_info:
            make_user_create(username="a" * (MIN_USERNAME_LENGTH - 1))

        assert_single_error(exc_info.value, "username", FieldErrorCode.STRING_TOO_SHORT)

    def test_user_create_username_too_long_raises_validation_error(self) -> None:
        with pytest.raises(ValidationError) as exc_info:
            make_user_create(username="a" * (MAX_USERNAME_LENGTH + 1))

        assert_single_error(exc_info.value, "username", FieldErrorCode.STRING_TOO_LONG)

    def test_user_create_username_invalid_characters_raises_validation_error(self) -> None:
        with pytest.raises(ValidationError) as exc_info:
            make_user_create(username="new-user")

        assert_single_error(exc_info.value, "username", FieldErrorCode.STRING_PATTERN_MISMATCH)

    def test_user_create_email_upper_case_normalized_to_lower_case(self) -> None:
        assert make_user_create(email=EMAIL.upper()).email == EMAIL

    def test_user_create_email_without_domain_raises_validation_error(self) -> None:
        with pytest.raises(ValidationError) as exc_info:
            make_user_create(email=USERNAME)

        assert_single_error(exc_info.value, "email", EMAIL_SYNTAX_ERROR_CODE)

    def test_user_create_email_non_ascii_raises_validation_error(self) -> None:
        with pytest.raises(ValidationError) as exc_info:
            make_user_create(email=NON_ASCII_EMAIL)

        assert_single_error(exc_info.value, "email", FieldErrorCode.INVALID_FORMAT)

    def test_user_create_password_no_break_spaces_normalized_to_spaces(self) -> None:
        password = PASSWORD.replace(" ", NO_BREAK_SPACE)

        assert make_user_create(password=password).password == PASSWORD

    def test_user_create_password_too_short_raises_validation_error(self) -> None:
        with pytest.raises(ValidationError) as exc_info:
            make_user_create(password="a" * (MIN_PASSWORD_LENGTH - 1))

        assert_single_error(exc_info.value, "password", FieldErrorCode.STRING_TOO_SHORT)

    def test_user_create_password_too_long_raises_validation_error(self) -> None:
        with pytest.raises(ValidationError) as exc_info:
            make_user_create(password="a" * (MAX_PASSWORD_LENGTH + 1))

        assert_single_error(exc_info.value, "password", FieldErrorCode.STRING_TOO_LONG)


class TestUserResponse:
    def test_user_response_from_user_excludes_hashed_password(self) -> None:
        user = User(
            id=uuid.uuid7(),
            username=USERNAME,
            email=EMAIL,
            hashed_password=HASHED_PASSWORD,
            created_at=utc_now(),
        )

        assert UserResponse.model_validate(user).model_dump() == {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "created_at": user.created_at,
        }
