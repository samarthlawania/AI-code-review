from typing import Any

from sqlalchemy.orm import Session

from app.models import (
    PullRequest,
    Repository,
    ReviewComment,
    ReviewFinding,
    ReviewSession,
)


def create_repository(db: Session, **overrides: Any) -> Repository:
    values: dict[str, Any] = {
        "name": "widgets",
        "full_name": "acme/widgets",
        "html_url": "https://github.com/acme/widgets",
        "default_branch": "main",
    }
    repository = Repository(**(values | overrides))
    db.add(repository)
    db.commit()
    return repository


def create_pull_request(
    db: Session, repository: Repository | None = None, **overrides: Any
) -> PullRequest:
    repository = repository or create_repository(db)
    number = overrides.get("number", 7)
    values: dict[str, Any] = {
        "repository_id": repository.id,
        "number": number,
        "title": "Add widget cache",
        "state": "open",
        "author_login": "octocat",
        "html_url": f"{repository.html_url}/pull/{number}",
        "head_ref": "feature/cache",
        "head_sha": "a" * 40,
        "base_ref": "main",
    }
    pull_request = PullRequest(**(values | overrides))
    db.add(pull_request)
    db.commit()
    return pull_request


def create_review(
    db: Session, pull_request: PullRequest | None = None, **overrides: Any
) -> ReviewSession:
    pull_request = pull_request or create_pull_request(db)
    values: dict[str, Any] = {
        "pull_request_id": pull_request.id,
        "reviewer": "alice",
        "head_sha": pull_request.head_sha,
    }
    review = ReviewSession(**(values | overrides))
    db.add(review)
    db.commit()
    return review


def create_finding(
    db: Session, review: ReviewSession | None = None, **overrides: Any
) -> ReviewFinding:
    review = review or create_review(db)
    values: dict[str, Any] = {
        "review_session_id": review.id,
        "title": "Unbounded cache growth",
        "category": "performance",
        "severity": "high",
    }
    finding = ReviewFinding(**(values | overrides))
    db.add(finding)
    db.commit()
    return finding


def create_comment(
    db: Session, review: ReviewSession | None = None, **overrides: Any
) -> ReviewComment:
    review = review or create_review(db)
    values: dict[str, Any] = {
        "review_session_id": review.id,
        "author": "alice",
        "body": "Consider an LRU here.",
        "file_path": "src/cache.py",
        "line": 12,
    }
    comment = ReviewComment(**(values | overrides))
    db.add(comment)
    db.commit()
    return comment
