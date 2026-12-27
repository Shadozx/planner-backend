from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.v1 import auth, health
from app.core.auth import build_auth_config, create_password_hasher
from app.core.config import get_settings
from app.core.database import create_engine, create_session_factory
from app.core.exception_handlers import register_exception_handlers
from app.core.logging_config import setup_logging


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Settings are read at startup, not at import, so importing this module needs no .env
    settings = get_settings()
    setup_logging(settings)
    # Built first: a weak or repeated key stops the start before anything is opened
    app.state.auth_config = build_auth_config(settings)

    engine = create_engine(settings)
    app.state.engine = engine
    app.state.session_factory = create_session_factory(engine)

    password_hasher = create_password_hasher(settings)
    app.state.password_hasher = password_hasher

    try:
        yield
    finally:
        try:
            # Waits for the hashes already running and fails the ones still in the queue
            password_hasher.shutdown()
        finally:
            await engine.dispose()


# FastAPI(debug=...) is not passed on purpose: in debug mode Starlette answers 500s with
# an HTML traceback and bypasses the problem+json handler.
app = FastAPI(title="Planner API", lifespan=lifespan)

register_exception_handlers(app)
app.include_router(health.router)
app.include_router(auth.router, prefix="/api/v1")
