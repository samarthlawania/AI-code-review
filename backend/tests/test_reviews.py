import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.errors import GitHubError
from app.models import ReviewComment, ReviewSession
from tests import factories
from tests.fakes import FakeGitHubClient

API = "/api/v1"


def test_create_review_pins_the_reviewed_commit(
    client: TestClient, db_session: Session
) -> None:
    pull_request = factories.create_pull_request(db_session)

    response = client.post(
        f"{API}/pull-requests/{pull_request.id}/reviews",
        json={"reviewer": "alice", "summary": "First pass"},
    )

    assert response.status_code == 201
    review = response.json()
    assert review["status"] == "in_progress"
    assert review["reviewer"] == "alice"
    assert review["head_sha"] == pull_request.head_sha
    assert review["pull_request_number"] == 7
    assert review["repository_full_name"] == "acme/widgets"
    assert review["comments"] == [] and review["findings"] == []
    assert client.get(f"{API}/reviews/{review['id']}").json() == review


@pytest.mark.parametrize(
    "payload", [{}, {"reviewer": ""}, {"reviewer": "   "}, {"reviewer": "a", "x": 1}]
)
def test_create_review_rejects_invalid_payloads(
    client: TestClient, db_session: Session, payload: dict[str, object]
) -> None:
    pull_request = factories.create_pull_request(db_session)

    response = client.post(f"{API}/pull-requests/{pull_request.id}/reviews", json=payload)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_create_review_requires_existing_pull_request(client: TestClient) -> None:
    response = client.post(f"{API}/pull-requests/999/reviews", json={"reviewer": "a"})

    assert response.status_code == 404
    assert client.get(f"{API}/reviews/999").status_code == 404


def test_review_history_lists_newest_first_with_filters(
    client: TestClient, db_session: Session
) -> None:
    repository = factories.create_repository(db_session)
    first_pr = factories.create_pull_request(db_session, repository, number=1)
    second_pr = factories.create_pull_request(db_session, repository, number=2)
    older = factories.create_review(db_session, first_pr)
    newer = factories.create_review(db_session, second_pr, status="completed")
    factories.create_finding(db_session, older)
    factories.create_finding(db_session, older, status="resolved")
    factories.create_comment(db_session, older)

    def ids(query: str = "") -> list[int]:
        return [item["id"] for item in client.get(f"{API}/reviews?{query}").json()]

    assert ids() == [newer.id, older.id]
    assert ids("status=completed") == [newer.id]
    assert ids(f"pull_request_id={first_pr.id}") == [older.id]
    assert ids(f"repository_id={repository.id}") == [newer.id, older.id]
    assert ids("repository_id=999") == []
    assert client.get(f"{API}/reviews?status=nope").status_code == 422

    summary = client.get(f"{API}/reviews").json()[1]
    assert (summary["finding_count"], summary["open_finding_count"]) == (2, 1)
    assert summary["comment_count"] == 1


def test_add_inline_and_general_comments(client: TestClient, db_session: Session) -> None:
    review = factories.create_review(db_session)
    url = f"{API}/reviews/{review.id}/comments"

    inline = client.post(
        url, json={"body": "Use an LRU", "file_path": "src/cache.py", "line": 3}
    )
    general = client.post(url, json={"body": "Looks good overall", "author": "bob"})

    assert inline.status_code == 201
    assert inline.json()["author"] == "alice"  # defaults to the reviewer
    assert inline.json()["side"] == "RIGHT"
    assert inline.json()["published_at"] is None
    assert general.status_code == 201
    assert general.json()["file_path"] is None and general.json()["author"] == "bob"
    detail = client.get(f"{API}/reviews/{review.id}").json()
    assert [comment["body"] for comment in detail["comments"]] == [
        "Use an LRU",
        "Looks good overall",
    ]


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"body": ""},
        {"body": "x", "file_path": "a.py"},
        {"body": "x", "line": 3},
        {"body": "x", "file_path": "a.py", "line": 0},
        {"body": "x", "file_path": "a.py", "line": 1, "side": "MIDDLE"},
    ],
)
def test_add_comment_rejects_invalid_payloads(
    client: TestClient, db_session: Session, payload: dict[str, object]
) -> None:
    review = factories.create_review(db_session)

    response = client.post(f"{API}/reviews/{review.id}/comments", json=payload)

    assert response.status_code == 422


def test_completed_review_is_locked_until_reopened(
    client: TestClient, db_session: Session
) -> None:
    review = factories.create_review(db_session)
    url = f"{API}/reviews/{review.id}"

    completed = client.patch(url, json={"status": "completed", "summary": "Done"})
    assert completed.status_code == 200
    assert completed.json()["status"] == "completed"
    assert completed.json()["completed_at"] is not None
    assert completed.json()["summary"] == "Done"

    locked = client.post(f"{url}/comments", json={"body": "late"})
    assert locked.status_code == 409
    assert locked.json()["error"]["code"] == "conflict"

    reopened = client.patch(url, json={"status": "in_progress"})
    assert reopened.json()["completed_at"] is None
    assert client.post(f"{url}/comments", json={"body": "ok"}).status_code == 201
    assert client.post(f"{API}/reviews/999/comments", json={"body": "x"}).status_code == 404


def test_publish_sends_pending_comments_to_github_once(
    client: TestClient, db_session: Session, github: FakeGitHubClient
) -> None:
    repository = factories.create_repository(db_session, installation_id=42)
    pull_request = factories.create_pull_request(db_session, repository)
    review = factories.create_review(db_session, pull_request, summary="Overall")
    factories.create_comment(db_session, review, body="Inline", line=3, side="LEFT")
    factories.create_comment(db_session, review, body="General", file_path=None, line=None)
    url = f"{API}/reviews/{review.id}/publish"

    response = client.post(url)

    assert response.status_code == 200
    body = response.json()
    assert body["published_comments"] == 2
    assert body["review"]["github_review_id"] == 9001
    assert body["review"]["published_at"] is not None
    assert github.created_reviews == [
        {
            "full_name": "acme/widgets",
            "number": 7,
            "installation_id": 42,
            "commit_id": pull_request.head_sha,
            "body": "Overall\n\nGeneral",
            "comments": [
                {"path": "src/cache.py", "line": 3, "side": "LEFT", "body": "Inline"}
            ],
        }
    ]
    comments = client.get(f"{API}/reviews/{review.id}").json()["comments"]
    assert all(comment["published_at"] for comment in comments)

    again = client.post(url)
    assert again.status_code == 409
    assert len(github.created_reviews) == 1

    client.post(f"{API}/reviews/{review.id}/comments", json={"body": "One more"})
    assert client.post(url).json()["published_comments"] == 1
    assert github.created_reviews[1]["body"] == "One more"


def test_failed_publish_leaves_comments_unpublished(
    client: TestClient, db_session: Session, github: FakeGitHubClient
) -> None:
    review = factories.create_review(db_session)
    factories.create_comment(db_session, review)
    github.error = GitHubError("GitHub API request failed (HTTP 422): bad line")

    response = client.post(f"{API}/reviews/{review.id}/publish")

    assert response.status_code == 502
    db_session.expire_all()
    assert db_session.get(ReviewSession, review.id).published_at is None
    assert db_session.query(ReviewComment).one().published_at is None
    assert client.post(f"{API}/reviews/999/publish").status_code == 404


def test_dashboard_summarizes_activity(client: TestClient, db_session: Session) -> None:
    review = factories.create_review(db_session)
    factories.create_finding(db_session, review, severity="critical")
    factories.create_finding(db_session, review, severity="low")
    factories.create_finding(db_session, review, severity="low", status="dismissed")

    summary = client.get(f"{API}/dashboard").json()

    assert summary["repositories"] == 1
    assert summary["open_pull_requests"] == 1
    assert summary["reviews_in_progress"] == 1
    assert summary["reviews_completed"] == 0
    assert summary["open_findings"] == 2
    assert summary["open_findings_by_severity"] == {
        "critical": 1,
        "high": 0,
        "medium": 0,
        "low": 1,
    }
    assert [item["id"] for item in summary["recent_reviews"]] == [review.id]
