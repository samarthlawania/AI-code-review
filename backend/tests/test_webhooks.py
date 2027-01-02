import json
from typing import Any

import pytest
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.github.webhooks import compute_signature, verify_signature
from app.models import PullRequest, Repository, WebhookEvent
from app.services import webhook_service
from tests import factories
from tests.fakes import github_pull_request_payload

URL = "/api/v1/webhooks/github"
SECRET = "test-webhook-secret"


def deliver(
    client: TestClient,
    payload: Any,
    *,
    event: str | None = "pull_request",
    delivery: str | None = "delivery-1",
    secret: str = SECRET,
    signature: str | None = None,
) -> Response:
    body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
    headers = {
        "Content-Type": "application/json",
        "X-Hub-Signature-256": signature or compute_signature(secret, body),
    }
    if event:
        headers["X-GitHub-Event"] = event
    if delivery:
        headers["X-GitHub-Delivery"] = delivery
    return client.post(URL, content=body, headers=headers)


def pull_request_event(number: int = 7, **pr_overrides: Any) -> dict[str, Any]:
    return {
        "action": "opened",
        "pull_request": github_pull_request_payload(number, **pr_overrides),
        "repository": {"full_name": "acme/widgets"},
        "installation": {"id": 42},
    }


def events(db: Session) -> list[WebhookEvent]:
    return list(db.scalars(select(WebhookEvent).order_by(WebhookEvent.id)))


def test_verify_signature_accepts_only_the_matching_hmac() -> None:
    body = b'{"zen": "Keep it simple"}'
    valid = compute_signature(SECRET, body)

    assert verify_signature(SECRET, body, valid)
    assert not verify_signature(SECRET, body + b" ", valid)
    assert not verify_signature("other-secret", body, valid)
    assert not verify_signature(SECRET, body, valid.removeprefix("sha256="))
    assert not verify_signature(SECRET, body, None)
    assert not verify_signature(SECRET, body, "sha256=é")


def test_ping_is_recorded(client: TestClient, db_session: Session) -> None:
    response = deliver(client, {"zen": "Keep it simple"}, event="ping")

    assert response.status_code == 202
    assert response.json() == {
        "delivery_id": "delivery-1",
        "event_type": "ping",
        "status": "processed",
        "duplicate": False,
    }
    (event,) = events(db_session)
    assert event.payload == {"zen": "Keep it simple"}
    assert event.processed_at is not None


@pytest.mark.parametrize(
    "kwargs",
    [
        {"secret": "wrong-secret"},
        {"signature": "sha256=" + "0" * 64},
        {"signature": "sha1=abc"},
    ],
)
def test_invalid_signature_is_rejected_and_not_stored(
    client: TestClient, db_session: Session, kwargs: dict[str, str]
) -> None:
    factories.create_repository(db_session)

    response = deliver(client, pull_request_event(), **kwargs)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"
    assert events(db_session) == []
    assert db_session.scalars(select(PullRequest)).all() == []


def test_missing_signature_is_rejected(client: TestClient) -> None:
    response = client.post(
        URL, json={}, headers={"X-GitHub-Event": "ping", "X-GitHub-Delivery": "d"}
    )

    assert response.status_code == 401


def test_webhooks_are_refused_when_no_secret_is_configured(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "github_webhook_secret", None)

    response = deliver(client, {}, event="ping")

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "webhook_not_configured"


def test_pull_request_event_upserts_pull_request(
    client: TestClient, db_session: Session
) -> None:
    repository = factories.create_repository(db_session)

    opened = deliver(client, pull_request_event(title="Initial"), delivery="d-1")
    edited = deliver(
        client,
        pull_request_event(title="Edited", state="closed", additions=5),
        delivery="d-2",
    )

    assert opened.status_code == 202 and opened.json()["status"] == "processed"
    assert edited.status_code == 202
    (pull_request,) = db_session.scalars(select(PullRequest)).all()
    assert pull_request.repository_id == repository.id
    assert (pull_request.title, pull_request.state) == ("Edited", "closed")
    assert pull_request.additions == 5
    assert db_session.get(Repository, repository.id).installation_id == 42
    assert [event.action for event in events(db_session)] == ["opened", "opened"]


def test_duplicate_delivery_is_processed_only_once(
    client: TestClient, db_session: Session
) -> None:
    factories.create_repository(db_session)

    first = deliver(client, pull_request_event(title="Original"), delivery="same-id")
    replay = deliver(client, pull_request_event(title="Replayed"), delivery="same-id")

    assert first.status_code == 202 and first.json()["duplicate"] is False
    assert replay.status_code == 200
    assert replay.json() == {
        "delivery_id": "same-id",
        "event_type": "pull_request",
        "status": "processed",
        "duplicate": True,
    }
    assert len(events(db_session)) == 1
    assert db_session.scalars(select(PullRequest)).one().title == "Original"


def test_events_for_unknown_repositories_and_types_are_ignored(
    client: TestClient, db_session: Session
) -> None:
    unknown_repo = deliver(client, pull_request_event(), delivery="d-1")
    unknown_type = deliver(client, {"action": "created"}, event="star", delivery="d-2")

    assert unknown_repo.json()["status"] == "ignored"
    assert unknown_type.json()["status"] == "ignored"
    assert db_session.scalars(select(PullRequest)).all() == []
    assert len(events(db_session)) == 2


@pytest.mark.parametrize(
    ("payload", "kwargs"),
    [
        (b"not json", {}),
        ([1, 2, 3], {}),
        ({}, {"event": None}),
        ({}, {"delivery": None}),
    ],
)
def test_malformed_requests_are_rejected(
    client: TestClient, payload: Any, kwargs: dict[str, Any]
) -> None:
    response = deliver(client, payload, **kwargs)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "bad_request"


def test_malformed_pull_request_payload_is_recorded_as_failed_and_retryable(
    client: TestClient, db_session: Session
) -> None:
    factories.create_repository(db_session)
    broken = {"action": "opened", "repository": {"full_name": "acme/widgets"}}

    response = deliver(client, broken, delivery="d-1")

    assert response.status_code == 400
    (event,) = events(db_session)
    assert event.status == "failed"
    assert "pull_request" in event.error_message

    retried = deliver(client, pull_request_event(), delivery="d-1")
    assert retried.status_code == 202
    assert retried.json()["status"] == "processed"
    assert len(db_session.scalars(select(PullRequest)).all()) == 1


def test_unexpected_processing_errors_use_the_error_envelope(
    db_session: Session, github: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.db.session import get_db
    from app.main import app

    def explode(*args: object) -> None:
        raise RuntimeError("database on fire")

    monkeypatch.setattr(webhook_service, "_process", explode)
    app.dependency_overrides[get_db] = lambda: db_session
    try:
        with TestClient(app, raise_server_exceptions=False) as client:
            response = deliver(client, {}, event="ping")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 500
    assert response.json() == {
        "error": {
            "code": "internal_error",
            "message": "An unexpected error occurred.",
            "details": None,
        }
    }
    assert events(db_session)[0].status == "failed"
