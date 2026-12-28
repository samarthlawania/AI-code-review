import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.health import router as health_router
from app.api.routes.repository_management import (
    router as repository_management_router,
)
from app.api.routes.reviews import router as reviews_router
from app.core.config import settings

logging.basicConfig(level=settings.log_level)
logging.getLogger("app").setLevel(settings.log_level)

app = FastAPI(
    title=settings.app_name,
    description="Backend API for the AI Code Review platform.",
    version=settings.api_version,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[str(origin).rstrip("/") for origin in settings.cors_allowed_origins],
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.get("/", tags=["root"])
def root() -> dict[str, str]:
    return {"message": settings.app_name}


app.include_router(health_router)
api_prefix = f"/api/{settings.api_version}"
app.include_router(repository_management_router, prefix=api_prefix)
app.include_router(reviews_router, prefix=api_prefix)
