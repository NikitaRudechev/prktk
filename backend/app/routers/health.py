from fastapi import APIRouter

from app.config import settings

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
def health_check() -> dict[str, str]:
    """Return service health and active payment mode."""
    return {
        "status": "ok",
        "service": "rogakopyta-backend",
        "payment_mode": settings.payment_mode,
    }
