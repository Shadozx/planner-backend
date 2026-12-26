import asyncio
from dataclasses import replace
from datetime import timedelta

import pytest
from pytest_mock import MockerFixture
from sessionwarden import Argon2Hasher, AuthServiceBusy, PasswordTooShort
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import (
    MIN_PASSWORD_LENGTH,
    build_auth,
    build_auth_config,
    create_password_hasher,
)
from app.core.config import Settings

ACCESS_KEY = "unit-access-token-key-0123456789abcdef"
REFRESH_HMAC_KEY = "unit-refresh-hmac-key-0123456789abcdef"
REFRESH_SECRET_KEY = "unit-refresh-secret-key-0123456789abcdef"
EMAIL_FINGERPRINT_KEY = "unit-email-fingerprint-key-0123456789abcdef"
SHORT_KEY = "too-short"

KEYS = {
    "secret_key": ACCESS_KEY,
    "refresh_hmac_key": REFRESH_HMAC_KEY,
    "refresh_secret_key": REFRESH_SECRET_KEY,
    "email_fingerprint_key": EMAIL_FINGERPRINT_KEY,
}

ISSUER = "planner-test-issuer"
AUDIENCE = "planner-test-audience"
ACCESS_TOKEN_MINUTES = 5
SESSION_IDLE_DAYS = 7
SESSION_MAX_DAYS = 14
REUSE_GRACE_SECONDS = 10

PASSWORD = "correct horse battery staple"
HASHED_PASSWORD = "not-a-real-hash"
SINGLE_WORKER = 1
NO_QUEUE = 0


def make_settings(**overrides: object) -> Settings:
    # The database fields come from the environment the root conftest sets
    return Settings(**(KEYS | overrides))


class TestBuildAuthConfig:
    def test_build_auth_config_returns_keys_from_settings(self) -> None:
        config = build_auth_config(make_settings())

        assert config.secret_key == ACCESS_KEY
        assert config.refresh_hmac_key == REFRESH_HMAC_KEY
        assert config.refresh_secret_key == REFRESH_SECRET_KEY
        assert config.email_fingerprint_key == EMAIL_FINGERPRINT_KEY

    def test_build_auth_config_returns_token_claims_from_settings(self) -> None:
        config = build_auth_config(make_settings(jwt_issuer=ISSUER, jwt_audience=AUDIENCE))

        assert config.issuer == ISSUER
        assert config.audience == AUDIENCE

    def test_build_auth_config_returns_lifetimes_as_timedelta(self) -> None:
        settings = make_settings(
            access_token_expire_minutes=ACCESS_TOKEN_MINUTES,
            session_idle_days=SESSION_IDLE_DAYS,
            session_max_days=SESSION_MAX_DAYS,
            refresh_token_reuse_grace_seconds=REUSE_GRACE_SECONDS,
        )

        config = build_auth_config(settings)

        assert config.access_token_ttl == timedelta(minutes=ACCESS_TOKEN_MINUTES)
        assert config.session_idle_ttl == timedelta(days=SESSION_IDLE_DAYS)
        assert config.session_max_ttl == timedelta(days=SESSION_MAX_DAYS)
        assert config.refresh_reuse_grace == timedelta(seconds=REUSE_GRACE_SECONDS)

    def test_build_auth_config_returns_min_password_length_of_app(self) -> None:
        config = build_auth_config(make_settings())

        assert config.min_password_length == MIN_PASSWORD_LENGTH

    @pytest.mark.parametrize("key_name", KEYS)
    def test_build_auth_config_short_key_raises_value_error(self, key_name: str) -> None:
        settings = make_settings(**{key_name: SHORT_KEY})

        with pytest.raises(ValueError, match=key_name):
            build_auth_config(settings)

    def test_build_auth_config_repeated_key_raises_value_error(self) -> None:
        settings = make_settings(refresh_hmac_key=ACCESS_KEY)

        with pytest.raises(ValueError, match="refresh_hmac_key must differ from secret_key"):
            build_auth_config(settings)

    def test_build_auth_config_session_idle_days_greater_than_session_max_days_raises_value_error(
        self,
    ) -> None:
        settings = make_settings(
            session_idle_days=SESSION_MAX_DAYS, session_max_days=SESSION_IDLE_DAYS
        )

        with pytest.raises(ValueError, match="session_idle_ttl must not exceed session_max_ttl"):
            build_auth_config(settings)


class TestCreatePasswordHasher:
    async def test_create_password_hasher_sets_limits_from_settings(self) -> None:
        settings = make_settings(
            password_hash_concurrency=SINGLE_WORKER, password_hash_max_queue=NO_QUEUE
        )
        password_hasher = create_password_hasher(settings)

        try:
            # One worker and no queue: the second of two hashes started together has no room
            first, second = await asyncio.gather(
                password_hasher.hash(PASSWORD),
                password_hasher.hash(PASSWORD),
                return_exceptions=True,
            )
        finally:
            password_hasher.shutdown()

        assert isinstance(first, str)
        assert isinstance(second, AuthServiceBusy)


class TestBuildAuth:
    @pytest.fixture
    def password_hasher_mock(self, mocker: MockerFixture) -> Argon2Hasher:
        return mocker.AsyncMock(spec=Argon2Hasher)

    async def test_build_auth_returns_service_with_given_password_hasher(
        self, password_hasher_mock: Argon2Hasher
    ) -> None:
        password_hasher_mock.hash.return_value = HASHED_PASSWORD
        config = build_auth_config(make_settings())

        auth_service = build_auth(
            AsyncSession(expire_on_commit=False),
            config=config,
            password_hasher=password_hasher_mock,
        )

        assert await auth_service.hash_new_password(PASSWORD) == HASHED_PASSWORD

    async def test_build_auth_returns_service_with_given_config(
        self, password_hasher_mock: Argon2Hasher
    ) -> None:
        min_password_length = len(PASSWORD) + 1
        config = replace(
            build_auth_config(make_settings()), min_password_length=min_password_length
        )

        auth_service = build_auth(
            AsyncSession(expire_on_commit=False),
            config=config,
            password_hasher=password_hasher_mock,
        )

        with pytest.raises(PasswordTooShort) as exc_info:
            await auth_service.hash_new_password(PASSWORD)

        assert exc_info.value.min_length == min_password_length
