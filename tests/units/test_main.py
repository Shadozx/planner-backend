import json

import pytest
import structlog
from fastapi import FastAPI
from sessionwarden import Argon2Hasher, AuthConfig

from app.core.config import get_settings
from app.main import lifespan

PASSWORD = "correct horse battery staple"
WEAK_KEY_NAME = "REFRESH_HMAC_KEY"
WEAK_KEY = "too-short"
EVENT = "task_created"


class TestLifespan:
    async def test_lifespan_sets_auth_config_and_password_hasher(self, app: FastAPI) -> None:
        async with lifespan(app):
            assert isinstance(app.state.auth_config, AuthConfig)
            assert isinstance(app.state.password_hasher, Argon2Hasher)

    async def test_lifespan_sets_logging_up(
        self, app: FastAPI, capsys: pytest.CaptureFixture[str]
    ) -> None:
        async with lifespan(app):
            structlog.get_logger().info(EVENT)

        assert json.loads(capsys.readouterr().err)["event"] == EVENT

    async def test_lifespan_exit_shuts_password_hasher_down(self, app: FastAPI) -> None:
        async with lifespan(app):
            password_hasher = app.state.password_hasher

        # A hasher that is shut down takes no new work
        with pytest.raises(RuntimeError):
            await password_hasher.hash(PASSWORD)

    async def test_lifespan_weak_key_raises_value_error(
        self, app: FastAPI, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv(WEAK_KEY_NAME, WEAK_KEY)
        get_settings.cache_clear()

        with pytest.raises(ValueError, match=WEAK_KEY_NAME.lower()):
            async with lifespan(app):
                pass
