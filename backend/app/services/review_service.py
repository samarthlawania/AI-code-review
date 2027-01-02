"""Review management: sessions, comments and publishing to GitHub."""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.errors import ConflictError, NotFoundError
from app.github.client import GitHubClient
from app.github.schemas import GitHubReviewComment
from app.models import PullRequest, ReviewComment, ReviewSession
from app.models.enums import ReviewStatus
from app.schemas.review import (
    CommentCreate,
    PublishResult,
    ReviewCreate,
    ReviewRead,
    ReviewUpdate,
)
from app.services import pull_request_service

_REVIEW_OPTIONS = (
    joinedload(ReviewSession.pull_request).joinedload(PullRequest.repository),
    selectinload(ReviewSession.findings),
    selectinload(ReviewSession.comments),
)


def get_review(db: Session, review_id: int) -> ReviewSession:
    review = db.scalar(
        select(ReviewSession)
        .options(*_REVIEW_OPTIONS)
        .where(ReviewSession.id == review_id)
    )
    if review is None:
        raise NotFoundError(f"Review {review_id} was not found.")
    return review


def list_reviews(
    db: Session,
    *,
    pull_request_id: int | None = None,
    repository_id: int | None = None,
    status: ReviewStatus | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[ReviewSession]:
    query = (
        select(ReviewSession)
        .options(*_REVIEW_OPTIONS)
        .order_by(ReviewSession.id.desc())
    )
    if pull_request_id is not None:
        query = query.where(ReviewSession.pull_request_id == pull_request_id)
    if repository_id is not None:
        query = query.join(ReviewSession.pull_request).where(
            PullRequest.repository_id == repository_id
        )
    if status is not None:
        query = query.where(ReviewSession.status == status.value)
    return list(db.scalars(query.limit(limit).offset(offset)))


def create_review(db: Session, pull_request_id: int, data: ReviewCreate) -> ReviewSession:
    pull_request = pull_request_service.get_pull_request(db, pull_request_id)
    review = ReviewSession(
        pull_request=pull_request,
        reviewer=data.reviewer,
        summary=data.summary,
        head_sha=pull_request.head_sha,
    )
    db.add(review)
    db.commit()
    return get_review(db, review.id)


def update_review(db: Session, review_id: int, data: ReviewUpdate) -> ReviewSession:
    review = get_review(db, review_id)
    changes = data.model_dump(exclude_unset=True)
    if "summary" in changes:
        review.summary = changes["summary"]
    if changes.get("status") is not None:
        review.status = data.status.value  # type: ignore[union-attr]
        review.completed_at = (
            datetime.now(UTC) if data.status is ReviewStatus.COMPLETED else None
        )
    db.commit()
    db.refresh(review)
    return review


def ensure_in_progress(review: ReviewSession) -> None:
    if review.status != ReviewStatus.IN_PROGRESS.value:
        raise ConflictError(
            f"Review {review.id} is completed; reopen it before adding to it."
        )


def add_comment(db: Session, review_id: int, data: CommentCreate) -> ReviewComment:
    review = get_review(db, review_id)
    ensure_in_progress(review)
    comment = ReviewComment(
        review_session=review,
        author=data.author or review.reviewer,
        body=data.body,
        file_path=data.file_path,
        line=data.line,
        side=data.side.value,
    )
    db.add(comment)
    db.commit()
    db.refresh(comment)
    return comment


def publish_review(db: Session, review_id: int, github: GitHubClient) -> PublishResult:
    """Send all unpublished comments to GitHub as one pull request review.

    Inline comments keep their file and line; general comments and (on first
    publish) the review summary form the review body. Local state only changes
    after GitHub accepted the review, so a failed publish can simply be retried.
    """
    review = get_review(db, review_id)
    pending = [comment for comment in review.comments if comment.published_at is None]
    body_parts = [comment.body for comment in pending if comment.file_path is None]
    if review.summary and review.published_at is None:
        body_parts.insert(0, review.summary)
    if not pending and not body_parts:
        raise ConflictError("This review has nothing new to publish.")

    pull_request = review.pull_request
    repository = pull_request.repository
    github_review = github.create_review(
        repository.full_name,
        pull_request.number,
        repository.installation_id,
        commit_id=review.head_sha,
        body="\n\n".join(body_parts),
        comments=[
            GitHubReviewComment(
                path=comment.file_path,
                line=comment.line,  # type: ignore[arg-type]
                side=comment.side,
                body=comment.body,
            )
            for comment in pending
            if comment.file_path is not None
        ],
    )

    now = datetime.now(UTC)
    for comment in pending:
        comment.published_at = now
    review.github_review_id = github_review.id
    review.github_review_url = github_review.html_url
    review.published_at = now
    db.commit()
    db.refresh(review)
    return PublishResult(
        review=ReviewRead.model_validate(review), published_comments=len(pending)
    )
