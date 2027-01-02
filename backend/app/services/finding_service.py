from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.errors import NotFoundError
from app.models import PullRequest, ReviewFinding, ReviewSession
from app.models.enums import FindingCategory, FindingSeverity, FindingStatus
from app.schemas.review import FindingCreate, FindingUpdate
from app.services import review_service

_FINDING_OPTIONS = (
    joinedload(ReviewFinding.review_session)
    .joinedload(ReviewSession.pull_request)
    .joinedload(PullRequest.repository),
)
_NON_NULLABLE_FIELDS = {"title", "category", "severity", "status"}


def get_finding(db: Session, finding_id: int) -> ReviewFinding:
    finding = db.scalar(
        select(ReviewFinding)
        .options(*_FINDING_OPTIONS)
        .where(ReviewFinding.id == finding_id)
    )
    if finding is None:
        raise NotFoundError(f"Finding {finding_id} was not found.")
    return finding


def list_findings(
    db: Session,
    *,
    review_id: int | None = None,
    repository_id: int | None = None,
    status: FindingStatus | None = None,
    severity: FindingSeverity | None = None,
    category: FindingCategory | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[ReviewFinding]:
    if review_id is not None:
        review_service.get_review(db, review_id)
    query = (
        select(ReviewFinding)
        .options(*_FINDING_OPTIONS)
        .order_by(ReviewFinding.id.desc())
    )
    if review_id is not None:
        query = query.where(ReviewFinding.review_session_id == review_id)
    if repository_id is not None:
        query = (
            query.join(ReviewFinding.review_session)
            .join(ReviewSession.pull_request)
            .where(PullRequest.repository_id == repository_id)
        )
    if status is not None:
        query = query.where(ReviewFinding.status == status.value)
    if severity is not None:
        query = query.where(ReviewFinding.severity == severity.value)
    if category is not None:
        query = query.where(ReviewFinding.category == category.value)
    return list(db.scalars(query.limit(limit).offset(offset)))


def create_finding(db: Session, review_id: int, data: FindingCreate) -> ReviewFinding:
    review = review_service.get_review(db, review_id)
    review_service.ensure_in_progress(review)
    finding = ReviewFinding(
        review_session=review, **data.model_dump(mode="json")
    )
    db.add(finding)
    db.commit()
    db.refresh(finding)
    return finding


def update_finding(db: Session, finding_id: int, data: FindingUpdate) -> ReviewFinding:
    finding = get_finding(db, finding_id)
    for field, value in data.model_dump(exclude_unset=True, mode="json").items():
        if value is None and field in _NON_NULLABLE_FIELDS:
            continue
        setattr(finding, field, value)
    if data.status is not None:
        finding.resolved_at = (
            None if data.status is FindingStatus.OPEN else datetime.now(UTC)
        )
    db.commit()
    db.refresh(finding)
    return finding


def delete_finding(db: Session, finding_id: int) -> None:
    db.delete(get_finding(db, finding_id))
    db.commit()
