import logging
import time
from datetime import UTC, datetime

from celery import Task

from app.core.celery_app import celery_app
from app.db.session import SessionLocal
from app.models.review_job import ReviewJob

logger = logging.getLogger(__name__)


def _run_demo_review() -> None:
    time.sleep(1)


@celery_app.task(
    bind=True,
    name="app.tasks.review.execute_review",
    max_retries=3,
    default_retry_delay=10,
)
def execute_review(self: Task, review_job_id: int) -> None:
    with SessionLocal() as db:
        job = db.get(ReviewJob, review_job_id)
        if job is None:
            raise LookupError(f"Review job {review_job_id} does not exist.")
        if job.status in {"completed", "failed"}:
            return

        job.status = "running"
        if job.started_at is None:
            job.started_at = datetime.now(UTC)
        db.commit()

    try:
        _run_demo_review()
    except Exception as exc:
        if self.request.retries < self.max_retries:
            raise self.retry(exc=exc)

        with SessionLocal() as db:
            job = db.get(ReviewJob, review_job_id)
            if job is not None:
                job.status = "failed"
                job.error_message = str(exc)
                job.completed_at = datetime.now(UTC)
                db.commit()
        logger.exception("Review job %s failed", review_job_id)
        raise

    with SessionLocal() as db:
        job = db.get(ReviewJob, review_job_id)
        if job is not None:
            job.status = "completed"
            job.error_message = None
            job.completed_at = datetime.now(UTC)
            db.commit()
