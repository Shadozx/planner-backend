import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from pydantic import BaseModel
from sessionwarden import AuthServiceBusy

from app.core.config import get_settings
from app.core.error_codes import ErrorCode
from app.core.exception_handlers import (
    PASSWORD_HASH_RETRY_AFTER_SECONDS,
    register_exception_handlers,
)
from app.core.exceptions import (
    FieldError,
    NotFoundException,
    ServiceUnavailableException,
    ValidationException,
)

PROBLEM_JSON = "application/problem+json"
NOT_FOUND_MESSAGE = "Task not found"
FIELD_ERROR = FieldError(loc=("title",), code="too_short", detail="Title is too short")
UNHANDLED_MESSAGE = "secret internals"
PENDING_HASH_COUNT = 22


class TitlePayload(BaseModel):
    title: str


@pytest.fixture
def app() -> FastAPI:
    # A bare app with only the error handlers: these tests check handlers, not the whole API
    app = FastAPI()
    register_exception_handlers(app)

    @app.get("/raise-not-found")
    async def raise_not_found() -> None:
        raise NotFoundException(NOT_FOUND_MESSAGE)

    @app.get("/raise-field-error")
    async def raise_field_error() -> None:
        raise ValidationException(errors=[FIELD_ERROR])

    @app.post("/validate-body")
    async def validate_body(payload: TitlePayload) -> None: ...

    @app.get("/raise-auth-service-busy")
    async def raise_auth_service_busy() -> None:
        raise AuthServiceBusy(PENDING_HASH_COUNT)

    @app.get("/raise-unhandled")
    async def raise_unhandled() -> None:
        raise RuntimeError(UNHANDLED_MESSAGE)

    return app


class TestAppExceptionHandler:
    async def test_app_exception_handler_returns_problem_json(self, client: AsyncClient) -> None:
        response = await client.get("/raise-not-found")

        assert response.status_code == 404
        assert response.headers["content-type"] == PROBLEM_JSON
        assert response.json() == {
            "status": 404,
            "code": ErrorCode.NOT_FOUND,
            "detail": NOT_FOUND_MESSAGE,
        }

    async def test_app_exception_handler_validation_exception_returns_field_errors(
        self, client: AsyncClient
    ) -> None:
        response = await client.get("/raise-field-error")

        assert response.status_code == 422
        assert response.json()["errors"] == [
            {
                "loc": ["body", *FIELD_ERROR.loc],
                "code": FIELD_ERROR.code,
                "detail": FIELD_ERROR.detail,
            }
        ]


class TestPasswordHashQueueFullHandler:
    async def test_password_hash_queue_full_handler_returns_unavailable_with_retry_after(
        self, client: AsyncClient
    ) -> None:
        response = await client.get("/raise-auth-service-busy")

        assert response.status_code == 503
        assert response.headers["content-type"] == PROBLEM_JSON
        assert response.headers["Retry-After"] == str(PASSWORD_HASH_RETRY_AFTER_SECONDS)
        assert response.json() == {
            "status": 503,
            "code": ErrorCode.UNAVAILABLE,
            "detail": ServiceUnavailableException.default_message,
        }


class TestRequestValidationHandler:
    async def test_request_validation_handler_missing_field_returns_field_error(
        self, client: AsyncClient
    ) -> None:
        response = await client.post("/validate-body", json={})

        assert response.status_code == 422
        body = response.json()
        assert body["code"] == ErrorCode.VALIDATION_FAILED
        assert body["errors"][0]["loc"] == ["body", "title"]
        assert body["errors"][0]["code"] == "missing"


class TestHttpExceptionHandler:
    async def test_http_exception_handler_unknown_route_returns_not_found_code(
        self, client: AsyncClient
    ) -> None:
        response = await client.get("/no-such-route")

        assert response.status_code == 404
        assert response.json()["code"] == ErrorCode.NOT_FOUND

    async def test_http_exception_handler_wrong_method_returns_method_not_allowed_code(
        self, client: AsyncClient
    ) -> None:
        response = await client.delete("/raise-not-found")

        assert response.status_code == 405
        assert response.json()["code"] == ErrorCode.METHOD_NOT_ALLOWED


class TestGlobalExceptionHandler:
    async def test_global_exception_handler_hides_details(self, client: AsyncClient) -> None:
        response = await client.get("/raise-unhandled")

        assert response.status_code == 500
        assert response.json()["code"] == ErrorCode.INTERNAL_ERROR
        assert UNHANDLED_MESSAGE not in response.text

    async def test_global_exception_handler_debug_shows_details(
        self, client: AsyncClient, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("DEBUG", "true")
        get_settings.cache_clear()

        response = await client.get("/raise-unhandled")

        assert response.status_code == 500
        assert UNHANDLED_MESSAGE in response.json()["detail"]
