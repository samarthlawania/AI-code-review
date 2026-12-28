import logging

from celery import Celery

from app.core.config import settings

logging.getLogger("app").setLevel(settings.log_level)

celery_app = Celery(
    "ai_code_review",
    broker=settings.broker_url.get_secret_value(),
    backend=settings.result_backend.get_secret_value(),
    include=["app.tasks.review"],
)
celery_app.conf.update(
    accept_content=["json"],
    task_serializer="json",
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
)
