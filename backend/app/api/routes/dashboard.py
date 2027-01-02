from fastapi import APIRouter

from app.api.deps import DbSession
from app.schemas.dashboard import DashboardSummary
from app.services import dashboard_service

router = APIRouter(tags=["dashboard"])


@router.get(
    "/dashboard",
    response_model=DashboardSummary,
    summary="Counts and recent activity for the dashboard overview",
)
def get_dashboard(db: DbSession) -> DashboardSummary:
    return dashboard_service.get_summary(db)
