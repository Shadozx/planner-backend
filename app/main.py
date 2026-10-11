from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.v1 import health
from app.core.config import get_settings
from app.core.database import create_engine, create_session_factory
from app.core.exception_handlers import register_exception_handlers


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Settings are read at startup, not at import, so importing this module needs no .env
    engine = create_engine(get_settings())
    app.state.engine = engine
    app.state.session_factory = create_session_factory(engine)
    yield
    await engine.dispose()


# FastAPI(debug=...) is not passed on purpose: in debug mode Starlette answers 500s with
# an HTML traceback and bypasses the problem+json handler.
app = FastAPI(title="Planner API", lifespan=lifespan)

register_exception_handlers(app)
app.include_router(health.router)
