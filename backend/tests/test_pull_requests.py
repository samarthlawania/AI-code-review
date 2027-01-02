from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.errors import GitHubError, GitHubNotConfiguredError
from tests import factories
from tests.fakes import FakeGitHubClient

API = "/api/v1"


def test_sync_imports_metadata_and_pull_requests(
    client: TestClient, db_session: Session, github: FakeGitHubClient
) -> None:
    repository = factories.create_repository(db_session)
    github.app_configured = True
    github.installation_id = 42

    response = client.post(f"{API}/repositories/{repository.id}/sync")

    assert response.status_code == 200
    body = response.json()
    assert body["pull_requests_synced"] == 2
    assert body["repository"]["github_repo_id"] == 555
    assert body["repository"]["default_branch"] == "trunk"
    assert body["repository"]["is_private"] is True
    assert body["repository"]["installation_id"] == 42
    assert body["repository"]["last_synced_at"] is not None

    listed = client.get(f"{API}/repositories/{repository.id}/pull-requests").json()
    assert [(pr["number"], pr["state"]) for pr in listed] == [(7, "open"), (6, "merged")]
    assert listed[0]["repository_full_name"] == "acme/widgets"
    assert listed[0]["author_login"] == "octocat"


def test_sync_is_idempotent(client: TestClient, db_session: Session) -> None:
    repository = factories.create_repository(db_session)
    url = f"{API}/repositories/{repository.id}"

    client.post(f"{url}/sync")
    client.post(f"{url}/sync")

    assert len(client.get(f"{url}/pull-requests").json()) == 2


def test_list_pull_requests_filters_by_state(
    client: TestClient, db_session: Session
) -> None:
    repository = factories.create_repository(db_session)
    factories.create_pull_request(db_session, repository, number=1, state="open")
    factories.create_pull_request(db_session, repository, number=2, state="closed")
    url = f"{API}/repositories/{repository.id}/pull-requests"

    assert [pr["number"] for pr in client.get(url).json()] == [2, 1]
    assert [pr["number"] for pr in client.get(f"{url}?state=open").json()] == [1]
    assert client.get(f"{url}?limit=1").json()[0]["number"] == 2
    assert client.get(f"{url}?state=bogus").status_code == 422
    assert client.get(f"{API}/repositories/999/pull-requests").status_code == 404


def test_get_pull_request_and_refresh(client: TestClient, db_session: Session) -> None:
    pull_request = factories.create_pull_request(db_session)
    url = f"{API}/pull-requests/{pull_request.id}"

    stored = client.get(url)
    assert stored.status_code == 200
    assert stored.json()["title"] == "Add widget cache"
    assert stored.json()["additions"] is None

    refreshed = client.get(f"{url}?refresh=true").json()
    assert refreshed["id"] == pull_request.id
    assert refreshed["title"] == "Refreshed"
    assert (refreshed["additions"], refreshed["deletions"]) == (10, 4)

    assert client.get(f"{API}/pull-requests/999").status_code == 404


def test_pull_request_files_include_parsed_diffs(
    client: TestClient, db_session: Session
) -> None:
    pull_request = factories.create_pull_request(db_session)

    response = client.get(f"{API}/pull-requests/{pull_request.id}/files")

    assert response.status_code == 200
    source, binary = response.json()
    assert source["filename"] == "src/cache.py"
    assert (source["additions"], source["deletions"]) == (2, 1)
    lines = source["hunks"][0]["lines"]
    assert lines[1] == {
        "type": "deletion",
        "content": "CACHE = {}",
        "old_line": 2,
        "new_line": None,
    }
    assert lines[2]["type"] == "addition" and lines[2]["new_line"] == 2
    assert binary["patch"] is None and binary["hunks"] == []
    assert client.get(f"{API}/pull-requests/999/files").status_code == 404


def test_github_failures_are_reported_consistently(
    client: TestClient, db_session: Session, github: FakeGitHubClient
) -> None:
    pull_request = factories.create_pull_request(db_session)

    github.error = GitHubError("GitHub API request failed (HTTP 500).")
    failed = client.get(f"{API}/pull-requests/{pull_request.id}/files")
    assert failed.status_code == 502
    assert failed.json()["error"]["code"] == "github_error"

    github.error = GitHubNotConfiguredError("GitHub App credentials are not configured.")
    unconfigured = client.post(f"{API}/repositories/{pull_request.repository_id}/sync")
    assert unconfigured.status_code == 503
    assert unconfigured.json()["error"]["code"] == "github_not_configured"
