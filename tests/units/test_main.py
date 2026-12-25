import pytest
from fastapi import FastAPI
from sessionwarden import Argon2Hasher, AuthConfig

from app.core.config import get_settings
from app.main import lifespan

PASSWORD = "correct horse battery staple"
WEAK_KEY_NAME = "REFRESH_HMAC_KEY"
WEAK_KEY = "too-short"


async def test_lifespan_sets_up_auth(app: FastAPI) -> None:
    async with lifespan(app):
        assert isinstance(app.state.auth_config, AuthConfig)
        assert isinstance(app.state.password_hasher, Argon2Hasher)


async def test_lifespan_shuts_password_hasher_down(app: FastAPI) -> None:
    async with lifespan(app):
        password_hasher = app.state.password_hasher

    # A hasher that is shut down takes no new work
    with pytest.raises(RuntimeError):
        await password_hasher.hash(PASSWORD)


async def test_lifespan_refuses_to_start_with_weak_key(
    app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(WEAK_KEY_NAME, WEAK_KEY)
    get_settings.cache_clear()

    with pytest.raises(ValueError, match=WEAK_KEY_NAME.lower()):
        async with lifespan(app):
            pass
