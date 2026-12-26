import pytest

from app.core.error_codes import ErrorCode
from app.core.exceptions import AppException, FieldError

MESSAGE = "User with this email already exists"
LOC = ("email",)
FIELD_ERROR = FieldError(loc=LOC, code=ErrorCode.ALREADY_EXISTS, detail=MESSAGE)


class TestAppException:
    def test_app_exception_loc_given_creates_field_error(self) -> None:
        exception = AppException(MESSAGE, code=ErrorCode.ALREADY_EXISTS, loc=LOC)

        assert exception.errors == [FIELD_ERROR]

    @pytest.mark.parametrize(
        "errors",
        [
            pytest.param([FIELD_ERROR], id="errors_filled"),
            pytest.param([], id="errors_empty"),
        ],
    )
    def test_app_exception_loc_and_errors_together_raises_type_error(
        self, errors: list[FieldError]
    ) -> None:
        with pytest.raises(TypeError, match="loc and errors cannot be provided together"):
            AppException(MESSAGE, loc=LOC, errors=errors)
