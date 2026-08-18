from fastapi import APIRouter

router = APIRouter()

@router.get("/health", status_code=200)
def health_check():
    """
    Basic health check endpoint for container health probes.
    """
    return {"status": "healthy", "service": "memory_platform_api"}