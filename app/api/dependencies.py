from fastapi import Depends, Request
from sessionwarden import Argon2Hasher, AuthConfig
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import AppAuthService, build_auth
from app.core.database import get_session
from app.core.unit_of_work import UnitOfWork
from app.repositories.user_repository import UserRepository
from app.services.user_service import UserService


def get_auth_service(
    request: Request, session: AsyncSession = Depends(get_session)
) -> AppAuthService:
    auth_config: AuthConfig = request.app.state.auth_config
    password_hasher: Argon2Hasher = request.app.state.password_hasher
    return build_auth(session, config=auth_config, password_hasher=password_hasher)


def get_user_service(
    session: AsyncSession = Depends(get_session),
    auth_service: AppAuthService = Depends(get_auth_service),
) -> UserService:
    return UserService(
        user_repository=UserRepository(session),
        unit_of_work=UnitOfWork(session),
        auth_service=auth_service,
    )
