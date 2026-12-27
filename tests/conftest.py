import logging
from collections.abc import AsyncIterator, Iterator

import pytest
import structlog
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.core.config import get_settings
from app.main import app as main_app

TEST_ENV = {
    "POSTGRES_USER": "test_user",
    "POSTGRES_PASSWORD": "test_pass",
    "POSTGRES_SERVER": "localhost",
    "POSTGRES_PORT": "5432",
    "POSTGRES_DB": "test_db",
    # sessionwarden accepts only keys of 32 characters or more, no two alike
    "SECRET_KEY": "test-access-token-key-0123456789abcdef",
    "REFRESH_HMAC_KEY": "test-refresh-hmac-key-0123456789abcdef",
    "REFRESH_SECRET_KEY": "test-refresh-secret-key-0123456789abcdef",
    "EMAIL_FINGERPRINT_KEY": "test-email-fingerprint-key-0123456789abcdef",
    "DEBUG": "false",
}


@pytest.fixture(autouse=True)
def test_settings(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    # Environment variables take priority over .env, so tests never depend on a local .env
    for name, value in TEST_ENV.items():
        monkeypatch.setenv(name, value)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture(autouse=True)
def reset_logging() -> Iterator[None]:
    # setup_logging changes the whole process, and every test that runs the lifespan calls it
    root_logger = logging.getLogger()
    level = root_logger.level
    yield
    # Only our handler is removed. The full list is not restored: pytest adds and removes its own
    # handlers in every phase of a test, so a saved list would bring back the outdated ones
    for handler in root_logger.handlers.copy():
        if isinstance(handler.formatter, structlog.stdlib.ProcessorFormatter):
            root_logger.removeHandler(handler)
    root_logger.setLevel(level)
    structlog.reset_defaults()


@pytest.fixture
def app() -> FastAPI:
    return main_app


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    # Unhandled exceptions must come back as 500 responses, not be re-raised into the test
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
