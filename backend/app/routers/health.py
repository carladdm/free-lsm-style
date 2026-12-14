from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict:
    # No toca AWS: lo usa el health check del ALB.
    return {"status": "ok"}
