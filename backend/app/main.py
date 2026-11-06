from fastapi import FastAPI

from app.api.routes.health import router as health_router

app = FastAPI(
    title="AI Code Review API",
    description="Backend API for the AI Code Review platform.",
    version="0.1.0",
)


@app.get("/", tags=["root"])
def root() -> dict[str, str]:
    return {"message": "AI Code Review API"}


app.include_router(health_router)