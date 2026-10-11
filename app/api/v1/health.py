from fastapi import APIRouter

from app.schemas.health import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> HealthResponse:
    # Liveness only: answers "is the process up" and deliberately does not touch the database
    return HealthResponse(status="ok")
