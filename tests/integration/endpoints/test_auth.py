import uuid
from datetime import datetime, timedelta

import pytest
from httpx import AsyncClient, Response
from pytest_mock import MockerFixture
from sessionwarden import MAX_PASSWORD_LENGTH, Argon2Hasher, AuthService
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import MIN_PASSWORD_LENGTH
from app.core.error_codes import ErrorCode, FieldErrorCode
from app.models import User
from app.models.user import MAX_USERNAME_LENGTH
from app.schemas.validators import MIN_USERNAME_LENGTH

REGISTER_URL = "/api/v1/auth/register"

EMAIL = "new.user@example.com"
OTHER_EMAIL = "other.user@example.com"
# Valid for EmailStr, outside what the users table stores
NON_ASCII_EMAIL = "us\u00e9r@example.com"
USERNAME = "NewUser"
OTHER_USERNAME = "OtherUser"
PASSWORD = "correct horse battery staple"
# A zero-width space: long enough to pass the schema, turned down by the auth service
INVALID_CHARACTERS_PASSWORD = f"{PASSWORD}\u200b"

# The type Pydantic itself gives a field that is absent
MISSING_CODE = "missing"
UTC_OFFSET = timedelta(0)


def register_payload(
    *, username: str = USERNAME, email: str = EMAIL, password: str = PASSWORD
) -> dict[str, str]:
    return {"username": username, "email": email, "password": password}


def field_errors(response: Response) -> list[tuple[list[str], str]]:
    return [(error["loc"], error["code"]) for error in response.json().get("errors", [])]


@pytest.fixture
async def registered_user(db_client: AsyncClient) -> dict[str, str]:
    response = await db_client.post(REGISTER_URL, json=register_payload())
    assert response.status_code == 201

    return response.json()


class TestRegister:
    async def test_register_succeeds(self, db_client: AsyncClient) -> None:
        response = await db_client.post(REGISTER_URL, json=register_payload())

        assert response.status_code == 201
        body = response.json()
        assert uuid.UUID(body["id"])
        assert body["username"] == USERNAME
        assert body["email"] == EMAIL
        assert datetime.fromisoformat(body["created_at"]).utcoffset() == UTC_OFFSET

    async def test_register_returns_no_password_or_hash(self, db_client: AsyncClient) -> None:
        response = await db_client.post(REGISTER_URL, json=register_payload())

        assert response.status_code == 201
        assert set(response.json()) == {"id", "username", "email", "created_at"}

    async def test_register_stores_password_as_hash(
        self,
        registered_user: dict[str, str],
        db_session: AsyncSession,
        password_hasher: Argon2Hasher,
    ) -> None:
        hashed_password = await db_session.scalar(
            select(User.hashed_password).where(User.id == uuid.UUID(registered_user["id"]))
        )

        assert hashed_password != PASSWORD
        assert await password_hasher.verify(PASSWORD, hashed_password)

    @pytest.mark.parametrize(
        "payload, field, code",
        [
            pytest.param(
                register_payload(username="a" * (MIN_USERNAME_LENGTH - 1)),
                "username",
                FieldErrorCode.STRING_TOO_SHORT,
                id="username_too_short",
            ),
            pytest.param(
                register_payload(username="a" * (MAX_USERNAME_LENGTH + 1)),
                "username",
                FieldErrorCode.STRING_TOO_LONG,
                id="username_too_long",
            ),
            pytest.param(
                register_payload(username="new-user"),
                "username",
                FieldErrorCode.STRING_PATTERN_MISMATCH,
                id="username_invalid_characters",
            ),
            pytest.param(
                register_payload(email=NON_ASCII_EMAIL),
                "email",
                FieldErrorCode.INVALID_FORMAT,
                id="email_non_ascii",
            ),
            pytest.param(
                register_payload(password="a" * (MIN_PASSWORD_LENGTH - 1)),
                "password",
                FieldErrorCode.STRING_TOO_SHORT,
                id="password_too_short",
            ),
            pytest.param(
                register_payload(password="a" * (MAX_PASSWORD_LENGTH + 1)),
                "password",
                FieldErrorCode.STRING_TOO_LONG,
                id="password_too_long",
            ),
            pytest.param(
                register_payload(password=INVALID_CHARACTERS_PASSWORD),
                "password",
                ErrorCode.VALIDATION_FAILED,
                id="password_invalid_characters",
            ),
        ],
    )
    async def test_register_invalid_payload_rejected(
        self, db_client: AsyncClient, payload: dict[str, str], field: str, code: str
    ) -> None:
        response = await db_client.post(REGISTER_URL, json=payload)

        assert response.status_code == 422
        assert field_errors(response) == [(["body", field], code)]

    @pytest.mark.parametrize(
        "field",
        [
            pytest.param("username", id="username"),
            pytest.param("email", id="email"),
            pytest.param("password", id="password"),
        ],
    )
    async def test_register_missing_required_field_rejected(
        self, db_client: AsyncClient, field: str
    ) -> None:
        payload = register_payload()
        del payload[field]

        response = await db_client.post(REGISTER_URL, json=payload)

        assert response.status_code == 422
        assert field_errors(response) == [(["body", field], MISSING_CODE)]

    async def test_register_existing_email_conflicts(
        self, db_client: AsyncClient, registered_user: dict[str, str]
    ) -> None:
        payload = register_payload(username=OTHER_USERNAME, email=registered_user["email"])

        response = await db_client.post(REGISTER_URL, json=payload)

        assert response.status_code == 409
        assert field_errors(response) == [(["body", "email"], ErrorCode.ALREADY_EXISTS)]

    async def test_register_existing_email_other_case_conflicts(
        self, db_client: AsyncClient, registered_user: dict[str, str]
    ) -> None:
        payload = register_payload(username=OTHER_USERNAME, email=registered_user["email"].upper())

        response = await db_client.post(REGISTER_URL, json=payload)

        assert response.status_code == 409
        assert field_errors(response) == [(["body", "email"], ErrorCode.ALREADY_EXISTS)]

    async def test_register_existing_username_other_case_conflicts(
        self, db_client: AsyncClient, registered_user: dict[str, str]
    ) -> None:
        payload = register_payload(username=registered_user["username"].upper(), email=OTHER_EMAIL)

        response = await db_client.post(REGISTER_URL, json=payload)

        assert response.status_code == 409
        assert field_errors(response) == [(["body", "username"], ErrorCode.ALREADY_EXISTS)]


class TestRegisterConcurrency:
    async def test_register_email_taken_after_check_conflicts(
        self, db_client: AsyncClient, registered_user: dict[str, str], mocker: MockerFixture
    ) -> None:
        # The losing request of a race: its check ran before the winner's commit and saw no user
        mocker.patch.object(AuthService, "ensure_email_available", autospec=True)
        payload = register_payload(username=OTHER_USERNAME, email=registered_user["email"])

        response = await db_client.post(REGISTER_URL, json=payload)

        assert response.status_code == 409
        assert response.json()["code"] == ErrorCode.ALREADY_EXISTS
