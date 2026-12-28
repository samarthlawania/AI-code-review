from datetime import UTC, datetime

from celery.exceptions import OperationalError
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.repository import Repository
from app.models.review_job import ReviewJob
from app.tasks.review import execute_review

router = APIRouter(prefix="/reviews", tags=["reviews"])


class ReviewJobCreate(BaseModel):
    repository_id: int
    pull_request_number: int = Field(gt=0)


class ReviewJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    repository_id: int
    pull_request_number: int
    status: str
    error_message: str | None
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None


def _get_review_job(db: Session, review_job_id: int) -> ReviewJob:
    job = db.get(ReviewJob, review_job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Review job not found.",
        )
    return job


@router.post(
    "",
    response_model=ReviewJobResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def submit_review(
    job_data: ReviewJobCreate,
    db: Session = Depends(get_db),
) -> ReviewJob:
    repository = db.get(Repository, job_data.repository_id)
    if repository is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Repository not found.",
        )

    job = ReviewJob(
        repository_id=repository.id,
        pull_request_number=job_data.pull_request_number,
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    try:
        execute_review.delay(job.id)
    except OperationalError as exc:
        job.status = "failed"
        job.error_message = f"Unable to enqueue review job: {exc}"
        job.completed_at = datetime.now(UTC)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Review job could not be queued.",
        ) from exc

    return job


@router.get("", response_model=list[ReviewJobResponse])
def list_review_jobs(db: Session = Depends(get_db)) -> list[ReviewJob]:
    return list(db.scalars(select(ReviewJob).order_by(ReviewJob.id)).all())


@router.get("/{review_job_id}", response_model=ReviewJobResponse)
def get_review_job(
    review_job_id: int,
    db: Session = Depends(get_db),
) -> ReviewJob:
    return _get_review_job(db, review_job_id)
