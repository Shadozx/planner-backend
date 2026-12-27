from collections.abc import AsyncIterator
from typing import Any

from fastapi import Request
from sqlalchemy import ExceptionContext, MetaData, event
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.core.config import Settings

# Explicit names keep every constraint droppable in a downgrade and identical in all environments
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}
HIDDEN_ERROR_DETAIL = "[hidden]"


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def hide_error_detail(context: ExceptionContext) -> None:
    # Postgres lists the values of the failing row in DETAIL, and the driver's error prints it
    # in every traceback: hide_parameters does not reach that text
    # Any: detail is set by the driver and by SQLAlchemy's wrapper, not by a common base class
    error: Any = context.original_exception
    while error is not None:
        if getattr(error, "detail", None):
            error.detail = HIDDEN_ERROR_DETAIL
        error = error.__cause__


def create_engine(settings: Settings) -> AsyncEngine:
    # pre_ping replaces connections the server has dropped (e.g. after a Postgres restart)
    # hide_parameters keeps emails and password hashes out of error texts, which end up in logs
    engine = create_async_engine(settings.database_url, pool_pre_ping=True, hide_parameters=True)
    event.listen(engine.sync_engine, "handle_error", hide_error_detail)

    return engine


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    session_factory: async_sessionmaker[AsyncSession] = request.app.state.session_factory
    async with session_factory() as session:
        yield session
