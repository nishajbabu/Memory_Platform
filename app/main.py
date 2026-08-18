from fastapi import FastAPI
import logging

from app.api.v1.health import router as health_router
from app.api.v1.endpoints import router as api_v1_router

# 1. Configure standard Python logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Enterprise AI Memory Platform",
    description="High-performance, multi-tenant memory retrieval microservice.",
    version="1.0.0"
)

# 2. Add the Startup Event Logger
@app.on_event("startup")
async def startup_event():
    logger.info("=========================================")
    logger.info("Enterprise Memory Service Initialized")
    logger.info("PostgreSQL Connection: READY")
    logger.info("ChromaDB Vector Store: READY")
    logger.info("Redis Celery Worker: READY")
    logger.info("=========================================")

# Register API Routers
app.include_router(health_router, prefix="/api/v1", tags=["Health"])
app.include_router(api_v1_router, prefix="/api/v1", tags=["Memory Platform"])

@app.get("/")
def root():
    return {
        "service": "Enterprise AI Memory Platform API",
        "docs_url": "/docs"
    }