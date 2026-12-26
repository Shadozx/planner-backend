import re
from typing import Any, LiteralString

from pydantic_core import PydanticCustomError
from sessionwarden import (
    MAX_PASSWORD_LENGTH,
    is_supported_email,
    normalize_email,
    normalize_password,
    password_length,
)

from app.core.auth import MIN_PASSWORD_LENGTH
from app.core.error_codes import FieldErrorCode
from app.models.user import MAX_USERNAME_LENGTH

MIN_USERNAME_LENGTH = 3
USERNAME_PATTERN = re.compile(r"[a-zA-Z0-9_]+")


def field_error(
    code: FieldErrorCode,
    message: LiteralString,
    context: dict[str, Any] | None = None,
) -> PydanticCustomError:
    return PydanticCustomError(code.value, message, context)


def username_validator(username: str) -> str:
    username = username.strip()

    if len(username) < MIN_USERNAME_LENGTH:
        raise field_error(
            FieldErrorCode.STRING_TOO_SHORT,
            "Username must be at least {min_length} characters",
            {"min_length": MIN_USERNAME_LENGTH},
        )

    if len(username) > MAX_USERNAME_LENGTH:
        raise field_error(
            FieldErrorCode.STRING_TOO_LONG,
            "Username must be at most {max_length} characters",
            {"max_length": MAX_USERNAME_LENGTH},
        )

    if not USERNAME_PATTERN.fullmatch(username):
        raise field_error(
            FieldErrorCode.STRING_PATTERN_MISMATCH,
            "Username can only contain letters, numbers and underscores",
        )

    return username


def email_address_validator(email: str) -> str:
    # Runs after EmailStr has checked the syntax; this narrows it to what the users table stores
    email = normalize_email(email)

    if not is_supported_email(email):
        raise field_error(
            FieldErrorCode.INVALID_FORMAT,
            "Email address must contain only ASCII letters, digits and symbols",
        )

    return email


def password_validator(password: str) -> str:
    # Both limits count the form that gets hashed. The maximum comes first: password_length does
    # not normalize a string too long to be a password at all, which would hold up the event loop
    # for a body of megabytes
    if password_length(password) > MAX_PASSWORD_LENGTH:
        raise field_error(
            FieldErrorCode.STRING_TOO_LONG,
            "Password must be at most {max_length} characters",
            {"max_length": MAX_PASSWORD_LENGTH},
        )

    password = normalize_password(password)

    if len(password) < MIN_PASSWORD_LENGTH:
        raise field_error(
            FieldErrorCode.STRING_TOO_SHORT,
            "Password must be at least {min_length} characters",
            {"min_length": MIN_PASSWORD_LENGTH},
        )

    return password
