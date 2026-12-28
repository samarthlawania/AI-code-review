import os
from collections.abc import Generator, Iterator

os.environ["DATABASE_URL"] = "postgresql+psycopg://test:test@localhost/test"

import pytest
from celery.exceptions import OperationalError
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.repository import Repository
from app.models.review_job import ReviewJob
from app.tasks import review as review_tasks


@pytest.fixture
def database() -> Iterator[sessionmaker[Session]]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    testing_session_local = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
    )
    Base.metadata.create_all(bind=engine)
    yield testing_session_local
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture
def client(database: sessionmaker[Session]) -> Iterator[TestClient]:
    def override_get_db() -> Generator[Session, None, None]:
        with database() as db:
            yield db

    original_overrides = app.dependency_overrides.copy()
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    app.dependency_overrides.update(original_overrides)


def _create_repository(database: sessionmaker[Session]) -> int:
    with database() as db:
        repository = Repository(
            name="Repository",
            full_name="owner/repo",
            html_url="https://github.com/owner/repo",
        )
        db.add(repository)
        db.commit()
        return repository.id


def test_review_api_submits_and_retrieves_job(
    client: TestClient,
    database: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository_id = _create_repository(database)
    enqueued_job_ids: list[int] = []
    monkeypatch.setattr(
        review_tasks.execute_review,
        "delay",
        lambda job_id: enqueued_job_ids.append(job_id),
    )

    response = client.post(
        "/api/v1/reviews",
        json={"repository_id": repository_id, "pull_request_number": 12},
    )

    assert response.status_code == 202
    job = response.json()
    assert job["status"] == "queued"
    assert job["repository_id"] == repository_id
    assert job["pull_request_number"] == 12
    assert enqueued_job_ids == [job["id"]]

    assert client.get(f"/api/v1/reviews/{job['id']}").json() == job
    assert client.get("/api/v1/reviews").json() == [job]
    assert client.get("/api/v1/reviews/999").status_code == 404


def test_review_submission_validates_repository_and_pr_number(
    client: TestClient,
) -> None:
    missing_repository = client.post(
        "/api/v1/reviews",
        json={"repository_id": 404, "pull_request_number": 12},
    )
    assert missing_repository.status_code == 404

    invalid_pr_number = client.post(
        "/api/v1/reviews",
        json={"repository_id": 404, "pull_request_number": 0},
    )
    assert invalid_pr_number.status_code == 422


def test_review_submission_records_queue_failure(
    client: TestClient,
    database: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository_id = _create_repository(database)

    def fail_to_enqueue(job_id: int) -> None:
        raise OperationalError("Redis unavailable")

    monkeypatch.setattr(
        review_tasks.execute_review,
        "delay",
        fail_to_enqueue,
    )
    response = client.post(
        "/api/v1/reviews",
        json={"repository_id": repository_id, "pull_request_number": 12},
    )

    assert response.status_code == 503
    with database() as db:
        job = db.scalar(select(ReviewJob))
        assert job is not None
        assert job.status == "failed"
        assert "Redis unavailable" in job.error_message
        assert job.completed_at is not None


def test_review_task_updates_job_status(
    database: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository_id = _create_repository(database)
    with database() as db:
        job = ReviewJob(repository_id=repository_id, pull_request_number=12)
        db.add(job)
        db.commit()
        job_id = job.id

    monkeypatch.setattr(review_tasks, "SessionLocal", database)
    monkeypatch.setattr(review_tasks, "_run_demo_review", lambda: None)

    result = review_tasks.execute_review.apply(args=(job_id,))

    assert result.successful()
    with database() as db:
        job = db.get(ReviewJob, job_id)
        assert job is not None
        assert job.status == "completed"
        assert job.started_at is not None
        assert job.completed_at is not None


def test_review_task_records_failure_after_retries(
    database: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository_id = _create_repository(database)
    with database() as db:
        job = ReviewJob(repository_id=repository_id, pull_request_number=12)
        db.add(job)
        db.commit()
        job_id = job.id

    def fail_review() -> None:
        raise RuntimeError("demonstration failure")

    monkeypatch.setattr(review_tasks, "SessionLocal", database)
    monkeypatch.setattr(review_tasks, "_run_demo_review", fail_review)
    monkeypatch.setattr(review_tasks.execute_review, "max_retries", 0)

    result = review_tasks.execute_review.apply(args=(job_id,))

    assert result.failed()
    with database() as db:
        job = db.get(ReviewJob, job_id)
        assert job is not None
        assert job.status == "failed"
        assert job.error_message == "demonstration failure"
        assert job.completed_at is not None
