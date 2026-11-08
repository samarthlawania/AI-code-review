from fastapi import FastAPI

from app.api.routes.health import router as health_router
from app.api.routes.repository_management import (
    router as repository_management_router,
)

app = FastAPI(
    title="AI Code Review API",
    description="Backend API for the AI Code Review platform.",
    version="0.1.0",
)


@app.get("/", tags=["root"])
def root() -> dict[str, str]:
    return {"message": "AI Code Review API"}


app.include_router(health_router)
app.include_router(repository_management_router)
