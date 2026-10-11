import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from pydantic import BaseModel

from app.core.config import get_settings
from app.core.error_codes import ErrorCode
from app.core.exception_handlers import register_exception_handlers
from app.core.exceptions import FieldError, NotFoundException, ValidationException

PROBLEM_JSON = "application/problem+json"
NOT_FOUND_MESSAGE = "Task not found"
FIELD_ERROR = FieldError(loc=("body", "title"), code="too_short", detail="Title is too short")
UNHANDLED_MESSAGE = "secret internals"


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

    @app.get("/raise-unhandled")
    async def raise_unhandled() -> None:
        raise RuntimeError(UNHANDLED_MESSAGE)

    return app


async def test_app_exception_returns_problem_json(client: AsyncClient) -> None:
    response = await client.get("/raise-not-found")

    assert response.status_code == 404
    assert response.headers["content-type"] == PROBLEM_JSON
    assert response.json() == {
        "status": 404,
        "code": ErrorCode.NOT_FOUND,
        "detail": NOT_FOUND_MESSAGE,
    }


async def test_app_exception_returns_field_errors(client: AsyncClient) -> None:
    response = await client.get("/raise-field-error")

    assert response.status_code == 422
    assert response.json()["errors"] == [
        {"loc": list(FIELD_ERROR.loc), "code": FIELD_ERROR.code, "detail": FIELD_ERROR.detail}
    ]


async def test_request_validation_error_returns_problem_json(client: AsyncClient) -> None:
    response = await client.post("/validate-body", json={})

    assert response.status_code == 422
    body = response.json()
    assert body["code"] == ErrorCode.VALIDATION_FAILED
    assert body["errors"][0]["loc"] == ["body", "title"]
    assert body["errors"][0]["code"] == "missing"


async def test_unknown_route_returns_not_found_code(client: AsyncClient) -> None:
    response = await client.get("/no-such-route")

    assert response.status_code == 404
    assert response.json()["code"] == ErrorCode.NOT_FOUND


async def test_wrong_method_returns_method_not_allowed_code(client: AsyncClient) -> None:
    response = await client.delete("/raise-not-found")

    assert response.status_code == 405
    assert response.json()["code"] == ErrorCode.METHOD_NOT_ALLOWED


async def test_unhandled_exception_hides_details(client: AsyncClient) -> None:
    response = await client.get("/raise-unhandled")

    assert response.status_code == 500
    assert response.json()["code"] == ErrorCode.INTERNAL_ERROR
    assert UNHANDLED_MESSAGE not in response.text


async def test_unhandled_exception_shows_details_in_debug(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DEBUG", "true")
    get_settings.cache_clear()

    response = await client.get("/raise-unhandled")

    assert response.status_code == 500
    assert UNHANDLED_MESSAGE in response.json()["detail"]
