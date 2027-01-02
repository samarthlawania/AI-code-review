from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import PullRequest, Repository, ReviewFinding, ReviewSession
from app.models.enums import (
    FindingSeverity,
    FindingStatus,
    PullRequestState,
    ReviewStatus,
)
from app.schemas.dashboard import DashboardSummary
from app.schemas.review import ReviewRead
from app.services import review_service


def get_summary(db: Session) -> DashboardSummary:
    def count(model: type, *conditions: object) -> int:
        return db.scalar(select(func.count()).select_from(model).where(*conditions)) or 0

    by_severity = dict(
        db.execute(
            select(ReviewFinding.severity, func.count())
            .where(ReviewFinding.status == FindingStatus.OPEN.value)
            .group_by(ReviewFinding.severity)
        ).all()
    )
    return DashboardSummary(
        repositories=count(Repository),
        open_pull_requests=count(
            PullRequest, PullRequest.state == PullRequestState.OPEN.value
        ),
        reviews_in_progress=count(
            ReviewSession, ReviewSession.status == ReviewStatus.IN_PROGRESS.value
        ),
        reviews_completed=count(
            ReviewSession, ReviewSession.status == ReviewStatus.COMPLETED.value
        ),
        open_findings=sum(by_severity.values()),
        open_findings_by_severity={
            severity.value: by_severity.get(severity.value, 0)
            for severity in FindingSeverity
        },
        recent_reviews=[
            ReviewRead.model_validate(review)
            for review in review_service.list_reviews(db, limit=5)
        ],
    )
