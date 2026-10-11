from dataclasses import dataclass
from typing import ClassVar

from app.core.error_codes import ErrorCode

REQUEST_VALIDATION_FAILED_MESSAGE = "Request validation failed"


@dataclass(frozen=True)
class FieldError:
    loc: tuple[str | int, ...]
    code: str
    detail: str


class AppException(Exception):
    status_code: ClassVar[int] = 500
    default_code: ClassVar[ErrorCode] = ErrorCode.INTERNAL_ERROR
    default_message: ClassVar[str] = "Internal server error"

    def __init__(
        self,
        message: str | None = None,
        *,
        code: ErrorCode | None = None,
        errors: list[FieldError] | None = None,
    ) -> None:
        self.message = self.default_message if message is None else message
        self.code = self.default_code if code is None else code
        self.errors = list(errors or [])
        super().__init__(self.message)


class NotFoundException(AppException):
    status_code = 404
    default_code = ErrorCode.NOT_FOUND
    default_message = "Resource not found"


class AlreadyExistsException(AppException):
    status_code = 409
    default_code = ErrorCode.ALREADY_EXISTS
    default_message = "Resource already exists"


class AuthenticationException(AppException):
    status_code = 401
    default_code = ErrorCode.AUTHENTICATION_REQUIRED
    default_message = "Authentication failed"


class ValidationException(AppException):
    status_code = 422
    default_code = ErrorCode.VALIDATION_FAILED
    default_message = REQUEST_VALIDATION_FAILED_MESSAGE
