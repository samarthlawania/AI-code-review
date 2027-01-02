import json
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Request, Response, status

from app.api.deps import DbSession
from app.core.config import settings
from app.core.errors import AppError, BadRequestError, UnauthorizedError
from app.github.webhooks import verify_signature
from app.schemas.common import error_responses
from app.schemas.webhook import WebhookResponse
from app.services import webhook_service

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


class WebhookNotConfiguredError(AppError):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    code = "webhook_not_configured"


async def verified_payload(
    request: Request,
    x_hub_signature_256: Annotated[str | None, Header()] = None,
) -> dict[str, Any]:
    """Authenticate the raw body before anything else looks at it."""
    if settings.github_webhook_secret is None:
        raise WebhookNotConfiguredError("GITHUB_WEBHOOK_SECRET is not configured.")
    body = await request.body()
    secret = settings.github_webhook_secret.get_secret_value()
    if not verify_signature(secret, body, x_hub_signature_256):
        raise UnauthorizedError("Invalid or missing webhook signature.")
    try:
        payload = json.loads(body)
    except ValueError as exc:
        raise BadRequestError("Webhook body is not valid JSON.") from exc
    if not isinstance(payload, dict):
        raise BadRequestError("Webhook body must be a JSON object.")
    return payload


@router.post(
    "/github",
    response_model=WebhookResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Receive a GitHub webhook delivery",
    description=(
        "Verifies the `X-Hub-Signature-256` HMAC, records the delivery and "
        "processes it once. A redelivered `X-GitHub-Delivery` id returns `200` "
        "with `duplicate: true` and is not processed again."
    ),
    responses={200: {"model": WebhookResponse}, **error_responses(400, 401, 503)},
)
def receive_github_webhook(
    response: Response,
    db: DbSession,
    payload: Annotated[dict[str, Any], Depends(verified_payload)],
    x_github_event: Annotated[str | None, Header(max_length=100)] = None,
    x_github_delivery: Annotated[str | None, Header(max_length=100)] = None,
) -> WebhookResponse:
    if not x_github_event or not x_github_delivery:
        raise BadRequestError(
            "X-GitHub-Event and X-GitHub-Delivery headers are required."
        )
    result = webhook_service.receive_event(
        db, delivery_id=x_github_delivery, event_type=x_github_event, payload=payload
    )
    if result.duplicate:
        response.status_code = status.HTTP_200_OK
    return result
