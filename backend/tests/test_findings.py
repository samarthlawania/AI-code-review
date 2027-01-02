import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests import factories

API = "/api/v1"
VALID = {
    "title": "SQL built with string formatting",
    "description": "User input reaches the query unescaped.",
    "category": "security",
    "severity": "critical",
    "file_path": "src/db.py",
    "line_start": 10,
    "line_end": 14,
}


def test_create_finding(client: TestClient, db_session: Session) -> None:
    review = factories.create_review(db_session)

    response = client.post(f"{API}/reviews/{review.id}/findings", json=VALID)

    assert response.status_code == 201
    finding = response.json()
    assert finding["status"] == "open"
    assert finding["resolved_at"] is None
    assert finding["review_session_id"] == review.id
    assert finding["pull_request_id"] == review.pull_request_id
    assert finding["repository_full_name"] == "acme/widgets"
    assert {key: finding[key] for key in VALID} == VALID
    assert client.get(f"{API}/reviews/{review.id}/findings").json() == [finding]


@pytest.mark.parametrize(
    "changes",
    [
        {"title": ""},
        {"title": None},
        {"category": "style"},
        {"severity": "blocker"},
        {"severity": None},
        {"line_start": 0},
        {"line_start": 20, "line_end": 10},
        {"line_start": None},
        {"file_path": None},
        {"status": "resolved"},
    ],
)
def test_create_finding_rejects_invalid_payloads(
    client: TestClient, db_session: Session, changes: dict[str, object]
) -> None:
    review = factories.create_review(db_session)

    response = client.post(f"{API}/reviews/{review.id}/findings", json=VALID | changes)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_create_finding_requires_open_existing_review(
    client: TestClient, db_session: Session
) -> None:
    completed = factories.create_review(db_session, status="completed")

    assert client.post(f"{API}/reviews/999/findings", json=VALID).status_code == 404
    assert client.get(f"{API}/reviews/999/findings").status_code == 404
    assert (
        client.post(f"{API}/reviews/{completed.id}/findings", json=VALID).status_code
        == 409
    )


def test_finding_status_transitions_track_resolution_time(
    client: TestClient, db_session: Session
) -> None:
    finding = factories.create_finding(db_session)
    url = f"{API}/findings/{finding.id}"

    resolved = client.patch(url, json={"status": "resolved"}).json()
    assert resolved["status"] == "resolved" and resolved["resolved_at"] is not None

    dismissed = client.patch(url, json={"status": "dismissed"}).json()
    assert dismissed["status"] == "dismissed" and dismissed["resolved_at"] is not None

    reopened = client.patch(url, json={"status": "open"}).json()
    assert reopened["status"] == "open" and reopened["resolved_at"] is None


def test_update_finding_fields(client: TestClient, db_session: Session) -> None:
    finding = factories.create_finding(db_session, description="Old")
    url = f"{API}/findings/{finding.id}"

    updated = client.patch(
        url,
        json={"severity": "low", "category": "code_quality", "description": None},
    )

    assert updated.status_code == 200
    body = updated.json()
    assert (body["severity"], body["category"]) == ("low", "code_quality")
    assert body["description"] is None
    assert body["title"] == finding.title
    assert body["status"] == "open"

    assert client.patch(url, json={"severity": "urgent"}).status_code == 422
    assert client.patch(url, json={"file_path": "x.py"}).status_code == 422
    assert client.patch(f"{API}/findings/999", json={"status": "open"}).status_code == 404


def test_delete_finding(client: TestClient, db_session: Session) -> None:
    finding = factories.create_finding(db_session)
    url = f"{API}/findings/{finding.id}"

    assert client.delete(url).status_code == 204
    assert client.delete(url).status_code == 404
    assert client.get(f"{API}/reviews/{finding.review_session_id}/findings").json() == []


def test_list_findings_filters(client: TestClient, db_session: Session) -> None:
    repository = factories.create_repository(db_session)
    review = factories.create_review(
        db_session, factories.create_pull_request(db_session, repository)
    )
    other_repository = factories.create_repository(
        db_session, full_name="acme/gadgets", name="gadgets"
    )
    other_review = factories.create_review(
        db_session, factories.create_pull_request(db_session, other_repository)
    )
    bug = factories.create_finding(db_session, review, category="bug", severity="low")
    perf = factories.create_finding(db_session, review, status="resolved")
    other = factories.create_finding(db_session, other_review, severity="critical")

    def ids(path: str) -> list[int]:
        response = client.get(f"{API}/{path}")
        assert response.status_code == 200
        return [item["id"] for item in response.json()]

    assert ids("findings") == [other.id, perf.id, bug.id]
    assert ids("findings?status=open") == [other.id, bug.id]
    assert ids("findings?severity=critical") == [other.id]
    assert ids("findings?category=bug") == [bug.id]
    assert ids(f"findings?repository_id={repository.id}") == [perf.id, bug.id]
    assert ids(f"reviews/{review.id}/findings?status=resolved") == [perf.id]
    assert ids(f"reviews/{review.id}/findings?limit=1") == [perf.id]
    assert client.get(f"{API}/findings?severity=nope").status_code == 422
