from collections.abc import AsyncIterator, Iterator

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sessionwarden import Argon2Hasher
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import build_auth_config, create_password_hasher
from app.core.config import get_settings
from app.core.database import get_session


@pytest.fixture
def password_hasher() -> Iterator[Argon2Hasher]:
    password_hasher = create_password_hasher(get_settings())
    yield password_hasher
    password_hasher.shutdown()


@pytest.fixture
async def db_client(
    app: FastAPI, db_session: AsyncSession, password_hasher: Argon2Hasher
) -> AsyncIterator[AsyncClient]:
    """Client of the app working in the database session of the test."""

    async def override_get_session() -> AsyncIterator[AsyncSession]:
        # What the test wrote is committed data to the request, as in a real database: a
        # rollback after a failed call would otherwise undo the test's own setup
        await db_session.commit()
        yield db_session

    # ASGITransport does not run the lifespan, which sets these in production
    app.state.auth_config = build_auth_config(get_settings())
    app.state.password_hasher = password_hasher
    app.dependency_overrides[get_session] = override_get_session

    try:
        transport = ASGITransport(app=app, raise_app_exceptions=False)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            yield client
    finally:
        del app.state.auth_config
        del app.state.password_hasher
        del app.dependency_overrides[get_session]
