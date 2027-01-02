from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from app.api.deps import DbSession, Limit, Offset
from app.models import ReviewFinding
from app.models.enums import FindingCategory, FindingSeverity, FindingStatus
from app.schemas.common import error_responses
from app.schemas.review import FindingCreate, FindingRead, FindingUpdate
from app.services import finding_service

router = APIRouter(tags=["findings"])

StatusFilter = Annotated[FindingStatus | None, Query(alias="status")]
SeverityFilter = Annotated[FindingSeverity | None, Query()]
CategoryFilter = Annotated[FindingCategory | None, Query()]


@router.post(
    "/reviews/{review_id}/findings",
    response_model=FindingRead,
    status_code=status.HTTP_201_CREATED,
    summary="Record a finding in a review",
    responses=error_responses(404, 409, 422),
)
def create_finding(review_id: int, data: FindingCreate, db: DbSession) -> ReviewFinding:
    return finding_service.create_finding(db, review_id, data)


@router.get(
    "/reviews/{review_id}/findings",
    response_model=list[FindingRead],
    summary="List the findings of a review",
    responses=error_responses(404),
)
def list_review_findings(
    review_id: int,
    db: DbSession,
    finding_status: StatusFilter = None,
    severity: SeverityFilter = None,
    category: CategoryFilter = None,
    limit: Limit = 50,
    offset: Offset = 0,
) -> list[ReviewFinding]:
    return finding_service.list_findings(
        db,
        review_id=review_id,
        status=finding_status,
        severity=severity,
        category=category,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/findings",
    response_model=list[FindingRead],
    summary="List findings across all reviews",
)
def list_findings(
    db: DbSession,
    repository_id: Annotated[int | None, Query()] = None,
    finding_status: StatusFilter = None,
    severity: SeverityFilter = None,
    category: CategoryFilter = None,
    limit: Limit = 50,
    offset: Offset = 0,
) -> list[ReviewFinding]:
    return finding_service.list_findings(
        db,
        repository_id=repository_id,
        status=finding_status,
        severity=severity,
        category=category,
        limit=limit,
        offset=offset,
    )


@router.patch(
    "/findings/{finding_id}",
    response_model=FindingRead,
    summary="Edit a finding, or resolve / dismiss / reopen it",
    responses=error_responses(404, 422),
)
def update_finding(finding_id: int, data: FindingUpdate, db: DbSession) -> ReviewFinding:
    return finding_service.update_finding(db, finding_id, data)


@router.delete(
    "/findings/{finding_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a finding",
    responses=error_responses(404),
)
def delete_finding(finding_id: int, db: DbSession) -> Response:
    finding_service.delete_finding(db, finding_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
