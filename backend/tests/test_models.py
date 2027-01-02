import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import func, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import engine
from app.models import (
    Base,
    PullRequest,
    Repository,
    ReviewComment,
    ReviewFinding,
    ReviewSession,
    WebhookEvent,
)
from tests import factories


def _count(db: Session, model: type) -> int:
    return db.scalar(select(func.count()).select_from(model)) or 0


def test_migrations_create_exactly_the_model_schema() -> None:
    with engine.connect() as connection:
        tables = set(inspect(connection).get_table_names())
        diff = compare_metadata(MigrationContext.configure(connection), Base.metadata)

    assert tables == {
        "alembic_version",
        "repositories",
        "pull_requests",
        "review_sessions",
        "review_findings",
        "review_comments",
        "webhook_events",
    }
    assert diff == []


def test_relationships_navigate_in_both_directions(db_session: Session) -> None:
    review = factories.create_review(db_session)
    finding = factories.create_finding(db_session, review)
    comment = factories.create_comment(db_session, review)
    db_session.expire_all()

    repository = db_session.scalars(select(Repository)).one()
    pull_request = repository.pull_requests[0]
    assert pull_request.repository is repository
    assert pull_request.review_sessions == [review]
    assert review.pull_request is pull_request
    assert review.findings == [finding]
    assert review.comments == [comment]
    assert finding.review_session is review
    assert comment.review_session is review


def test_new_rows_get_defaults_and_timestamps(db_session: Session) -> None:
    finding = factories.create_finding(db_session)
    db_session.refresh(finding)
    review = finding.review_session

    assert finding.status == "open"
    assert review.status == "in_progress"
    assert finding.created_at is not None
    assert finding.updated_at is not None
    assert review.pull_request.repository.is_active is True


def test_deleting_repository_cascades_to_all_children(db_session: Session) -> None:
    review = factories.create_review(db_session)
    factories.create_finding(db_session, review)
    factories.create_comment(db_session, review)
    repository_id = review.pull_request.repository_id
    db_session.expunge_all()

    # Delete through SQL so the database-level ON DELETE CASCADE is exercised.
    db_session.execute(Repository.__table__.delete().where(Repository.id == repository_id))
    db_session.commit()

    for model in (PullRequest, ReviewSession, ReviewFinding, ReviewComment):
        assert _count(db_session, model) == 0


def test_pull_request_number_is_unique_per_repository(db_session: Session) -> None:
    repository = factories.create_repository(db_session)
    other = factories.create_repository(
        db_session, full_name="acme/gadgets", name="gadgets"
    )
    factories.create_pull_request(db_session, repository, number=1)
    factories.create_pull_request(db_session, other, number=1)

    with pytest.raises(IntegrityError):
        factories.create_pull_request(db_session, repository, number=1)
    db_session.rollback()


def test_pull_request_requires_existing_repository(db_session: Session) -> None:
    repository = factories.create_repository(db_session)
    with pytest.raises(IntegrityError):
        factories.create_pull_request(db_session, repository, repository_id=999_999)
    db_session.rollback()


@pytest.mark.parametrize(
    "overrides",
    [
        {"severity": "catastrophic"},
        {"category": "style"},
        {"status": "wontfix"},
        {"line_start": 10, "line_end": 5},
    ],
)
def test_finding_check_constraints_reject_invalid_values(
    db_session: Session, overrides: dict[str, object]
) -> None:
    review = factories.create_review(db_session)
    with pytest.raises(IntegrityError):
        factories.create_finding(db_session, review, **overrides)
    db_session.rollback()


def test_webhook_delivery_id_is_unique(db_session: Session) -> None:
    db_session.add(WebhookEvent(delivery_id="d-1", event_type="ping", payload={}))
    db_session.commit()
    db_session.add(WebhookEvent(delivery_id="d-1", event_type="ping", payload={}))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()
