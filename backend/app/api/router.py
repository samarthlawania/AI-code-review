from fastapi import APIRouter

from app.api.routes import (
    dashboard,
    findings,
    health,
    pull_requests,
    repositories,
    reviews,
    webhooks,
)

api_router = APIRouter()
for module in (health, dashboard, repositories, pull_requests, reviews, findings, webhooks):
    api_router.include_router(module.router)
