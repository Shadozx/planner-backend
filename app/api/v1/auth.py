from fastapi import APIRouter, Depends, status

from app.api.dependencies import get_user_service
from app.schemas.user import UserCreate, UserResponse
from app.services.user_service import UserService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(
    data: UserCreate, user_service: UserService = Depends(get_user_service)
) -> UserResponse:
    return await user_service.register_user(data)
