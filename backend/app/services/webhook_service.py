"""Record and process GitHub webhook deliveries exactly once."""

import logging
from datetime import UTC, datetime
from typing import Any

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.errors import BadRequestError
from app.github.schemas import GitHubPullRequest
from app.models import WebhookEvent
from app.models.enums import WebhookEventStatus
from app.schemas.webhook import WebhookResponse
from app.services import pull_request_service, repository_service

logger = logging.getLogger(__name__)


def receive_event(
    db: Session, *, delivery_id: str, event_type: str, payload: dict[str, Any]
) -> WebhookResponse:
    repository = payload.get("repository")
    action = payload.get("action")
    # The unique delivery id makes the insert the atomic "have we seen this?"
    # check, so concurrent redeliveries cannot both be processed.
    event_id = db.scalar(
        insert(WebhookEvent)
        .values(
            delivery_id=delivery_id,
            event_type=event_type,
            action=action if isinstance(action, str) else None,
            repository_full_name=(
                repository.get("full_name") if isinstance(repository, dict) else None
            ),
            payload=payload,
        )
        .on_conflict_do_nothing(index_elements=[WebhookEvent.delivery_id])
        .returning(WebhookEvent.id)
    )
    db.commit()

    if event_id is None:
        event = db.scalars(
            select(WebhookEvent).where(WebhookEvent.delivery_id == delivery_id)
        ).one()
        # A delivery that failed earlier may be redelivered and retried.
        if event.status != WebhookEventStatus.FAILED.value:
            return _response(event, duplicate=True)
        event.payload = payload
    else:
        event = db.get_one(WebhookEvent, event_id)

    try:
        status = _process(db, event_type, payload)
    except (KeyError, TypeError, ValidationError) as exc:
        db.rollback()
        _finish(db, event, WebhookEventStatus.FAILED, f"Malformed payload: {exc!r}")
        raise BadRequestError(
            f"The '{event_type}' payload is missing required fields."
        ) from exc
    except Exception as exc:
        db.rollback()
        _finish(db, event, WebhookEventStatus.FAILED, repr(exc))
        raise
    _finish(db, event, status)
    return _response(event, duplicate=False)


def _process(
    db: Session, event_type: str, payload: dict[str, Any]
) -> WebhookEventStatus:
    if event_type == "ping":
        return WebhookEventStatus.PROCESSED
    if event_type == "pull_request":
        return _handle_pull_request(db, payload)
    return WebhookEventStatus.IGNORED


def _handle_pull_request(db: Session, payload: dict[str, Any]) -> WebhookEventStatus:
    full_name = payload["repository"]["full_name"]
    repository = repository_service.get_repository_by_full_name(db, full_name)
    if repository is None or not repository.is_active:
        logger.info("Ignoring pull_request event for unconnected repository %s", full_name)
        return WebhookEventStatus.IGNORED
    installation = payload.get("installation")
    if isinstance(installation, dict) and installation.get("id"):
        repository.installation_id = installation["id"]
    pull_request_service.upsert_pull_request(
        db, repository, GitHubPullRequest.from_api(payload["pull_request"])
    )
    return WebhookEventStatus.PROCESSED


def _finish(
    db: Session,
    event: WebhookEvent,
    status: WebhookEventStatus,
    error_message: str | None = None,
) -> None:
    event.status = status.value
    event.error_message = error_message
    event.processed_at = datetime.now(UTC)
    db.commit()


def _response(event: WebhookEvent, *, duplicate: bool) -> WebhookResponse:
    return WebhookResponse(
        delivery_id=event.delivery_id,
        event_type=event.event_type,
        status=WebhookEventStatus(event.status),
        duplicate=duplicate,
    )
