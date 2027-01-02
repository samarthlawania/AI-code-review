from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.deps import DbSession, GitHub, Limit, Offset
from app.models import ReviewComment, ReviewSession
from app.models.enums import ReviewStatus
from app.schemas.common import error_responses
from app.schemas.review import (
    CommentCreate,
    CommentRead,
    PublishResult,
    ReviewCreate,
    ReviewDetail,
    ReviewRead,
    ReviewUpdate,
)
from app.services import review_service

router = APIRouter(tags=["reviews"])


@router.post(
    "/pull-requests/{pull_request_id}/reviews",
    response_model=ReviewDetail,
    status_code=status.HTTP_201_CREATED,
    summary="Start a manual review of a pull request",
    responses=error_responses(404, 422),
)
def create_review(
    pull_request_id: int, data: ReviewCreate, db: DbSession
) -> ReviewSession:
    return review_service.create_review(db, pull_request_id, data)


@router.get("/reviews", response_model=list[ReviewRead], summary="Review history")
def list_reviews(
    db: DbSession,
    pull_request_id: Annotated[int | None, Query()] = None,
    repository_id: Annotated[int | None, Query()] = None,
    status: Annotated[ReviewStatus | None, Query()] = None,
    limit: Limit = 50,
    offset: Offset = 0,
) -> list[ReviewSession]:
    return review_service.list_reviews(
        db,
        pull_request_id=pull_request_id,
        repository_id=repository_id,
        status=status,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/reviews/{review_id}",
    response_model=ReviewDetail,
    summary="Get a review with its comments and findings",
    responses=error_responses(404),
)
def get_review(review_id: int, db: DbSession) -> ReviewSession:
    return review_service.get_review(db, review_id)


@router.patch(
    "/reviews/{review_id}",
    response_model=ReviewDetail,
    summary="Update the summary, or complete / reopen a review",
    responses=error_responses(404, 422),
)
def update_review(review_id: int, data: ReviewUpdate, db: DbSession) -> ReviewSession:
    return review_service.update_review(db, review_id, data)


@router.post(
    "/reviews/{review_id}/comments",
    response_model=CommentRead,
    status_code=status.HTTP_201_CREATED,
    summary="Add a general or line-specific comment to a review",
    responses=error_responses(404, 409, 422),
)
def add_comment(review_id: int, data: CommentCreate, db: DbSession) -> ReviewComment:
    return review_service.add_comment(db, review_id, data)


@router.post(
    "/reviews/{review_id}/publish",
    response_model=PublishResult,
    summary="Publish unpublished review comments to the GitHub pull request",
    responses=error_responses(404, 409, 502, 503),
)
def publish_review(review_id: int, db: DbSession, github: GitHub) -> PublishResult:
    return review_service.publish_review(db, review_id, github)
