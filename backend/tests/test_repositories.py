import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests import factories

URL = "/api/v1/repositories"


def test_repository_crud_lifecycle(client: TestClient) -> None:
    created = client.post(URL, json={"full_name": "acme/widgets", "installation_id": 42})
    assert created.status_code == 201
    repository = created.json()
    assert repository["name"] == "widgets"
    assert repository["html_url"] == "https://github.com/acme/widgets"
    assert repository["installation_id"] == 42
    assert repository["is_active"] is True
    repository_url = f"{URL}/{repository['id']}"

    assert client.get(repository_url).json() == repository
    assert [item["id"] for item in client.get(URL).json()] == [repository["id"]]

    updated = client.patch(
        repository_url, json={"default_branch": "develop", "is_active": False}
    )
    assert updated.status_code == 200
    assert updated.json()["default_branch"] == "develop"
    assert updated.json()["is_active"] is False
    assert updated.json()["installation_id"] == 42

    assert client.delete(repository_url).status_code == 204
    assert client.get(repository_url).status_code == 404
    assert client.get(URL).json() == []


def test_duplicate_repository_registration_is_rejected(client: TestClient) -> None:
    assert client.post(URL, json={"full_name": "acme/widgets"}).status_code == 201

    duplicate = client.post(URL, json={"full_name": "Acme/Widgets"})

    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "conflict"
    assert len(client.get(URL).json()) == 1


def test_duplicate_github_repo_id_is_rejected(client: TestClient) -> None:
    client.post(URL, json={"full_name": "acme/widgets", "github_repo_id": 1})

    duplicate = client.post(URL, json={"full_name": "acme/gadgets", "github_repo_id": 1})

    assert duplicate.status_code == 409


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"full_name": "no-owner"},
        {"full_name": "owner/repo/extra"},
        {"full_name": "owner/re po"},
        {"full_name": "acme/widgets", "installation_id": 0},
        {"full_name": "acme/widgets", "unexpected": True},
        {"full_name": "acme/widgets", "default_branch": ""},
    ],
)
def test_invalid_repository_payloads_are_rejected(
    client: TestClient, payload: dict[str, object]
) -> None:
    response = client.post(URL, json=payload)

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert error["details"]


def test_missing_repository_returns_consistent_error(client: TestClient) -> None:
    for response in (
        client.get(f"{URL}/999"),
        client.patch(f"{URL}/999", json={"is_active": False}),
        client.delete(f"{URL}/999"),
    ):
        assert response.status_code == 404
        assert response.json() == {
            "error": {
                "code": "not_found",
                "message": "Repository 999 was not found.",
                "details": None,
            }
        }
    assert client.get(f"{URL}/not-a-number").status_code == 422


def test_list_repositories_filters_and_paginates(
    client: TestClient, db_session: Session
) -> None:
    factories.create_repository(db_session, full_name="acme/alpha", name="alpha")
    factories.create_repository(db_session, full_name="acme/beta", name="beta")
    factories.create_repository(
        db_session, full_name="other/gamma", name="gamma", is_active=False
    )

    def names(query: str) -> list[str]:
        return [item["full_name"] for item in client.get(f"{URL}?{query}").json()]

    assert names("") == ["acme/alpha", "acme/beta", "other/gamma"]
    assert names("is_active=true") == ["acme/alpha", "acme/beta"]
    assert names("search=ACME") == ["acme/alpha", "acme/beta"]
    assert names("limit=1&offset=1") == ["acme/beta"]
    assert client.get(f"{URL}?limit=0").status_code == 422


def test_deleting_repository_removes_its_pull_requests(
    client: TestClient, db_session: Session
) -> None:
    pull_request = factories.create_pull_request(db_session)

    assert client.delete(f"{URL}/{pull_request.repository_id}").status_code == 204
    assert client.get(f"/api/v1/pull-requests/{pull_request.id}").status_code == 404
