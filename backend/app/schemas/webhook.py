from pydantic import BaseModel

from app.models.enums import WebhookEventStatus


class WebhookResponse(BaseModel):
    delivery_id: str
    event_type: str
    status: WebhookEventStatus
    duplicate: bool
