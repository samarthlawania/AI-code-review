from pydantic import BaseModel

from app.schemas.review import ReviewRead


class DashboardSummary(BaseModel):
    repositories: int
    open_pull_requests: int
    reviews_in_progress: int
    reviews_completed: int
    open_findings: int
    open_findings_by_severity: dict[str, int]
    recent_reviews: list[ReviewRead]
