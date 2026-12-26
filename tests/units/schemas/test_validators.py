import pytest
from pydantic_core import PydanticCustomError
from sessionwarden import MAX_EMAIL_LENGTH, MAX_PASSWORD_LENGTH

from app.core.auth import MIN_PASSWORD_LENGTH
from app.core.error_codes import FieldErrorCode
from app.models.user import MAX_USERNAME_LENGTH
from app.schemas.validators import (
    MIN_USERNAME_LENGTH,
    email_address_validator,
    field_error,
    password_validator,
    username_validator,
)

USERNAME = "New_User1"
EMAIL = "new.user@example.com"
EMAIL_DOMAIN = "@example.com"
PASSWORD = "correct horse battery staple"

# The same letter as one code point and as a letter with a combining accent
COMPOSED_LETTER = "\u00e9"
DECOMPOSED_LETTER = "e\u0301"
NO_BREAK_SPACE = "\u00a0"


class TestFieldError:
    def test_field_error_returns_error_with_code_and_message(self) -> None:
        error = field_error(
            FieldErrorCode.STRING_TOO_SHORT, "At least {min_length}", {"min_length": 1}
        )

        assert error.type == FieldErrorCode.STRING_TOO_SHORT
        assert error.message() == "At least 1"


class TestUsernameValidator:
    @pytest.mark.parametrize(
        "username",
        [
            pytest.param(USERNAME, id="letters_digits_underscore"),
            pytest.param("a" * MIN_USERNAME_LENGTH, id="min_length"),
            pytest.param("a" * MAX_USERNAME_LENGTH, id="max_length"),
        ],
    )
    def test_username_validator_valid_username_returns_username(self, username: str) -> None:
        assert username_validator(username) == username

    def test_username_validator_surrounding_spaces_returns_stripped(self) -> None:
        assert username_validator(f"  {USERNAME} ") == USERNAME

    @pytest.mark.parametrize(
        "username, code",
        [
            pytest.param(
                "a" * (MIN_USERNAME_LENGTH - 1), FieldErrorCode.STRING_TOO_SHORT, id="too_short"
            ),
            pytest.param(
                " " * MIN_USERNAME_LENGTH, FieldErrorCode.STRING_TOO_SHORT, id="only_spaces"
            ),
            pytest.param(
                "a" * (MAX_USERNAME_LENGTH + 1), FieldErrorCode.STRING_TOO_LONG, id="too_long"
            ),
            pytest.param("new user", FieldErrorCode.STRING_PATTERN_MISMATCH, id="inner_space"),
            pytest.param("new-user", FieldErrorCode.STRING_PATTERN_MISMATCH, id="hyphen"),
            pytest.param(
                f"us{COMPOSED_LETTER}r", FieldErrorCode.STRING_PATTERN_MISMATCH, id="non_ascii"
            ),
        ],
    )
    def test_username_validator_invalid_username_raises_field_error(
        self, username: str, code: FieldErrorCode
    ) -> None:
        with pytest.raises(PydanticCustomError) as exc_info:
            username_validator(username)

        assert exc_info.value.type == code


class TestEmailAddressValidator:
    def test_email_address_validator_upper_case_returns_normalized(self) -> None:
        assert email_address_validator(f" {EMAIL.upper()} ") == EMAIL

    @pytest.mark.parametrize(
        "email",
        [
            pytest.param(f"us{COMPOSED_LETTER}r{EMAIL_DOMAIN}", id="non_ascii"),
            pytest.param("a" * MAX_EMAIL_LENGTH + EMAIL_DOMAIN, id="too_long"),
        ],
    )
    def test_email_address_validator_unsupported_email_raises_invalid_format(
        self, email: str
    ) -> None:
        with pytest.raises(PydanticCustomError) as exc_info:
            email_address_validator(email)

        assert exc_info.value.type == FieldErrorCode.INVALID_FORMAT


class TestPasswordValidator:
    @pytest.mark.parametrize(
        "password",
        [
            pytest.param("a" * MIN_PASSWORD_LENGTH, id="min_length"),
            pytest.param("a" * MAX_PASSWORD_LENGTH, id="max_length"),
        ],
    )
    def test_password_validator_valid_password_returns_password(self, password: str) -> None:
        assert password_validator(password) == password

    @pytest.mark.parametrize(
        "password, normalized_password",
        [
            pytest.param(
                DECOMPOSED_LETTER * MAX_PASSWORD_LENGTH,
                COMPOSED_LETTER * MAX_PASSWORD_LENGTH,
                id="decomposed_letters",
            ),
            pytest.param(PASSWORD.replace(" ", NO_BREAK_SPACE), PASSWORD, id="no_break_spaces"),
        ],
    )
    def test_password_validator_not_normalized_returns_normalized(
        self, password: str, normalized_password: str
    ) -> None:
        assert password_validator(password) == normalized_password

    @pytest.mark.parametrize(
        "password, code",
        [
            pytest.param(
                "a" * (MIN_PASSWORD_LENGTH - 1), FieldErrorCode.STRING_TOO_SHORT, id="too_short"
            ),
            # Long enough as typed, but not in the form that gets hashed
            pytest.param(
                DECOMPOSED_LETTER * (MIN_PASSWORD_LENGTH - 1),
                FieldErrorCode.STRING_TOO_SHORT,
                id="too_short_after_normalization",
            ),
            pytest.param(
                "a" * (MAX_PASSWORD_LENGTH + 1), FieldErrorCode.STRING_TOO_LONG, id="too_long"
            ),
        ],
    )
    def test_password_validator_invalid_length_raises_field_error(
        self, password: str, code: FieldErrorCode
    ) -> None:
        with pytest.raises(PydanticCustomError) as exc_info:
            password_validator(password)

        assert exc_info.value.type == code
